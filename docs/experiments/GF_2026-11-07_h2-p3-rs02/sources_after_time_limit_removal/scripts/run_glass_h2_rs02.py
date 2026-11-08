"""One detached h2/p3 extraction on rs02, using its regenerated mesh."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / 'results/glass_convergence/GF_2026-11-07_h2-p3-rs02'
PALACE = ROOT.parent / 'spack/opt/spack/linux-skylake_avx512/palace-0.16.0-chre3if6nqdoikwqwnuxcxq6dwmgen6h/bin/palace-x86_64.bin'
MPI = ROOT.parent / 'spack/opt/spack/linux-skylake_avx512/openmpi-5.0.10-ebamp4hart65j263xemmcwipyoo4dsjy/bin/mpirun'


def load(p):
    return json.loads(p.read_text())


def save(p, x):
    tmp = p.with_suffix('.tmp')
    tmp.write_text(json.dumps(x, indent=2, allow_nan=False)+'\n')
    os.replace(tmp, p)


def sha(p):
    h = hashlib.sha256()
    with p.open('rb') as stream:
        for b in iter(lambda: stream.read(8*1024**2), b''):
            h.update(b)
    return h.hexdigest()


def avail():
    return int(next(s.split()[1] for s in Path('/proc/meminfo').read_text().splitlines() if s.startswith('MemAvailable:')))*1024


def rss(pid):
    rows = {}
    for p in Path('/proc').iterdir():
        if p.name.isdigit():
            try:
                f = (p/'stat').read_text().rsplit(')', 1)[1].split()
                rows[int(p.name)] = (int(f[1]), int(f[21])*os.sysconf('SC_PAGE_SIZE'))
            except (OSError, ValueError, IndexError):
                pass
    members = {pid}
    while True:
        more = members | {p for p, (parent, _) in rows.items() if parent in members}
        if more == members:
            return sum(v for p, (_, v) in rows.items() if p in members)
        members = more


def bounded():
    resource.setrlimit(resource.RLIMIT_AS, (64*1024**3, 64*1024**3))


def execute(stage, command, cap=True):
    save(RUN/'status.json', dict(status='RUNNING', stage=stage))
    print('Starting '+stage, flush=True)
    start, peak, reason = time.monotonic(), 0, None
    with (RUN/(stage+'.stdout.log')).open('x') as out, (RUN/(stage+'.stderr.log')).open('x') as err:
        p = subprocess.Popen(command, cwd=ROOT, stdout=out, stderr=err, start_new_session=True, preexec_fn=bounded if cap else None)
        save(RUN/(stage+'.started.json'), dict(pid=p.pid, command=command))
        while p.poll() is None:
            peak = max(peak, rss(p.pid))
            if avail() < 64*1024**3:
                reason = '64 GiB host available-memory reserve'
            if reason:
                os.killpg(p.pid, signal.SIGTERM)
                try:
                    p.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    os.killpg(p.pid, signal.SIGKILL)
                break
            time.sleep(1)
        code = p.wait()
    save(RUN/(stage+'.execution.json'), dict(returncode=code, stop_reason=reason, wall_seconds=time.monotonic()-start,
        peak_process_group_RSS_bytes=peak, sampling_interval_seconds=1, command=command,
        note='Sampled summed RSS includes shared pages per process; not a certified peak.'))
    if code or reason:
        raise RuntimeError(stage+' failed: '+str(reason or code))


def adopt_solver(pid, old_controller):
    """Monitor an existing child of a stopped controller without restarting it.

    The stopped parent leaves the launcher as a zombie on exit, preserving its
    kernel exit status until it is read here. The parent is retired afterwards.
    """
    import datetime
    stat_path = Path(f'/proc/{pid}/stat')
    fields = stat_path.read_text().rsplit(')', 1)[1].split()
    start_ticks = fields[19]
    hz = os.sysconf('SC_CLK_TCK')
    elapsed_at_handover = float(Path('/proc/uptime').read_text().split()[0])-int(start_ticks)/hz
    began, peak, reason = time.monotonic(), 0, None
    save(RUN/'status.json', dict(status='RUNNING', stage='solve', time_limit_seconds=None))
    print('Adopted existing solver; no wall-time cutoff. Solver PID '+str(pid), flush=True)
    while True:
        fields = stat_path.read_text().rsplit(')', 1)[1].split()
        if fields[19] != start_ticks:
            raise RuntimeError('Solver process identity changed during handover')
        if fields[0] == 'Z':
            code = os.waitstatus_to_exitcode(int(fields[49]))
            break
        peak = max(peak, rss(pid))
        if reason is None and avail() < 64*1024**3:
            reason = '64 GiB host available-memory reserve'
            os.killpg(pid, signal.SIGTERM)
            killed_at = time.monotonic()
        elif reason and time.monotonic()-killed_at > 15:
            os.killpg(pid, signal.SIGKILL)
        time.sleep(1)
    result = dict(returncode=code, stop_reason=reason,
        wall_seconds=elapsed_at_handover+time.monotonic()-began,
        wall_time_note='Elapsed reconstructed from launcher process start ticks and monotonic handover interval.',
        peak_process_group_RSS_bytes_after_handover=peak,
        peak_note='Peak applies only after monitor handover; original monitor peak was not recovered.',
        sampling_interval_seconds=1, command=load(RUN/'solve.started.json')['command'],
        time_limit_seconds=None, original_controller_pid=old_controller)
    save(RUN/'solve.execution.json', result)
    # Retire the stopped original parent only after reading the solver exit code.
    os.kill(old_controller, signal.SIGKILL)
    if code or reason:
        raise RuntimeError('solve failed: '+str(reason or code))


def finalize():
    execute('analyze', [sys.executable, __file__, 'analyze'])
    save(RUN/'result.json', dict(status='PASS', **load(RUN/'matrix_diagnostics.json'), execution=load(RUN/'solve.execution.json'),
        scope='New server four-terminal numerical extraction; convergence, calibration and physical-to-logical validation remain open.'))
    record = RUN/'record'
    record.mkdir()
    import shutil
    for name in ['registration.json','geometry_plan.json','config.json','audit.json','result.json', 'monitor_handover.json']:
        if (RUN/name).exists():
            shutil.copyfile(RUN/name, record/name)
    save(record/'EXPORT_MANIFEST.json', {p.name:sha(p) for p in record.iterdir() if p.is_file()})
    save(RUN/'closure.json', dict(status='COMPLETED', result_sha256=sha(RUN/'result.json')))
    save(RUN/'status.json', dict(status='PASS'))


def audit():
    from validate_e3_geometry import Checks
    from validate_glass_geometry import audit as check_mesh
    checks = Checks()
    try:
        result = check_mesh(RUN/'export', RUN/'geometry_plan.json', checks)
        inv = load(RUN/'export/inventory.json')
        v, t, n = inv['planar_nodes'], inv['planar_triangles'], inv['z_layers']
        # Euler relation for this connected disk triangulation, checked by serialized audit.
        e = v+t-1
        b = 2*e-3*t
        dof = v*(n+1)+2*(e*(2*n+1)+v*n)+t*(6*n+1)+b*n
        result.update(status='PASS', H1_p3=dof, checks=checks.rows)
        save(RUN/'audit.json', result)
    except Exception as error:
        save(RUN/'audit.json', dict(status='FAIL', error=str(error), checks=checks.rows))
        raise


def analyze():
    import numpy as np
    from e4_diagnostics import read_palace
    matrix = read_palace(RUN/'postpro', load(RUN/'config.json'), (RUN/'solve.stdout.log').read_text())
    c = np.asarray(matrix['C_F'])
    checks = dict(finite=bool(np.isfinite(c).all()), four_terminals=matrix['all_terminal_solves_converged'],
        H1_dimension=matrix['H1_unknowns']==[load(RUN/'audit.json')['H1_p3']],
        positive_energy=matrix['minimum_eigenvalue_F']>0, positive_rows=bool(np.all(c.sum(axis=1)>0)),
        signs=matrix['max_positive_offdiagonal_F']<=1e-22, symmetry=matrix['symmetry_relative']<=1e-10,
        energy=matrix['energy_closure_relative']<=1e-10, inverse=matrix['inverse_consistency_relative']<=1e-9)
    save(RUN/'matrix_diagnostics.json', dict(matrix=matrix, algebraic_checks=checks))
    if not all(checks.values()):
        raise RuntimeError('Algebraic checks failed; retain raw outputs')


def main():
    adopting = len(sys.argv)>1 and sys.argv[1]=='--adopt'
    if len(sys.argv)>1 and not adopting:
        return audit() if sys.argv[1]=='audit' else analyze()
    from notify_simulation_completion import identity
    save(RUN/'controller.json', dict(pid=os.getpid(), start_ticks=identity(os.getpid())))
    # Independent watcher must be watching before any solver work.
    for _ in range(120):
        if (RUN/'notification_watcher.json').exists():
            break
        time.sleep(1)
    else:
        raise RuntimeError('Notification watcher not started')
    try:
        if adopting:
            adopt_solver(int(sys.argv[2]), int(sys.argv[3]))
            finalize()
            return
        save(RUN/'status.json', dict(status='RUNNING', stage='mesh'))
        start = time.monotonic()
        while 'MESH_EXIT=' not in (RUN/'mesh.log').read_text():
            time.sleep(5)
        if 'MESH_EXIT=0' not in (RUN/'mesh.log').read_text():
            raise RuntimeError('Mesh generation failed')
        execute('audit', [sys.executable, __file__, 'audit'])
        cfg = load(RUN/'export/palace.json')
        cfg['Solver']['Order']=3
        cfg['Solver']['Linear'].update(Tol=1e-10, MaxIts=200, EstimatorMG=False)
        cfg['Solver']['Electrostatic']['Save']=1
        cfg['Problem']['Output']=str(RUN/'postpro')
        cfg['Problem']['OutputFormats']=dict(GridFunction=True, Paraview=False)
        save(RUN/'config.json', cfg)
        execute('dryrun', [str(PALACE), '--dry-run', str(RUN/'config.json')])
        if avail() < (6*48+64+4)*1024**3:
            raise RuntimeError('Insufficient available memory for six 48 GiB rank address-space ceilings and host reserve')
        execute('solve', [str(MPI), '-n', '6', 'bash', '-c', 'ulimit -v 50331648; exec "$@"', '_', str(PALACE), str(RUN/'config.json')], cap=False)
        finalize()
    except BaseException as error:
        traceback.print_exc()
        save(RUN/'result.json', dict(status='FAIL', error=str(error)))
        save(RUN/'status.json', dict(status='FAIL', error=str(error)))
        raise


if __name__=='__main__':
    main()
