"""Owner-authorized removal of the wall-time cutoff without restarting Palace."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT/'results/glass_convergence/GF_2026-11-07_h2-p3-rs02'
sys.path.insert(0, str(ROOT/'scripts'))
from notify_simulation_completion import identity


def load(p):
    return json.loads(p.read_text())


def save(p, data):
    temp=p.with_suffix('.tmp');temp.write_text(json.dumps(data,indent=2)+'\n');os.replace(temp,p)


def fields(pid):
    return Path(f'/proc/{pid}/stat').read_text().rsplit(')',1)[1].split()


def main():
    original=load(RUN/'controller.json')
    watch=load(RUN/'notification_watcher.json')
    config=load(RUN/'notification_config.json')
    solver=load(RUN/'solve.started.json')['pid']
    old=original['pid']
    assert identity(old)==original['start_ticks'], 'Original controller identity changed'
    assert config['controller_pid']==old
    assert fields(solver)[0]!='Z' and int(fields(solver)[1])==old, 'Solver must still be a live child of the original monitor'
    assert os.getpgid(solver)==solver
    assert load(RUN/'status.json')['stage']=='solve'
    assert not (RUN/'monitor_handover.json').exists(), 'Handover already recorded'
    watcher=watch['pid'];watch_ticks=identity(watcher)
    assert watch_ticks is not None
    started_at=datetime.now(timezone.utc).isoformat()
    worker_ids=[]
    for p in Path('/proc').iterdir():
        if p.name.isdigit():
            try:
                f=fields(int(p.name))
                if int(f[1])==solver:
                    worker_ids.append(dict(pid=int(p.name),start_ticks=f[19]))
            except (OSError,ValueError):
                pass
    assert len(worker_ids)==6, 'Expected six running solver ranks'
    log=(RUN/'monitor_handover.log').open('x')
    env=dict(os.environ,PYTHONPATH=str(ROOT/'results/rs02_h2_setup/python-packages')+':'+str(ROOT/'scripts'),OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
    new=None;newwatch=None;watcher_killed=False
    try:
        os.kill(watcher,signal.SIGSTOP)
        os.kill(old,signal.SIGSTOP)
        for _ in range(50):
            if fields(old)[0]=='T' and fields(watcher)[0]=='T':break
            time.sleep(.1)
        assert fields(old)[0]=='T' and fields(watcher)[0]=='T'
        shutil.copyfile(RUN/'controller.json', RUN/'controller.before_time_limit_removal.json')
        shutil.copyfile(RUN/'notification_config.json', RUN/'notification_config.before_time_limit_removal.json')
        (RUN/'notification_config.before_time_limit_removal.json').chmod(0o600)
        (RUN/'notification_watcher.json').rename(RUN/'notification_watcher.before_time_limit_removal.json')
        os.kill(watcher,signal.SIGKILL);watcher_killed=True
        new=subprocess.Popen([sys.executable,str(ROOT/'scripts/run_glass_h2_rs02.py'),'--adopt',str(solver),str(old)],cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        for _ in range(100):
            current=load(RUN/'controller.json')
            if current['pid']==new.pid:break
            if new.poll() is not None:raise RuntimeError('Replacement monitor exited before startup')
            time.sleep(.1)
        assert current['pid']==new.pid
        config.update(controller_pid=new.pid,controller_start_ticks=current['start_ticks'])
        save(RUN/'notification_config.json', config)
        for _ in range(100):
            if identity(watcher) is None:break
            time.sleep(.1)
        newwatch=subprocess.Popen([sys.executable,str(ROOT/'scripts/notify_simulation_completion.py'),'--config',str(RUN/'notification_config.json')],cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=(RUN/'notification_after_handover.log').open('x'),stderr=subprocess.STDOUT,start_new_session=True)
        for _ in range(100):
            state=load(RUN/'status.json')
            watching=(RUN/'notification_watcher.json').exists() and load(RUN/'notification_watcher.json').get('pid')==newwatch.pid
            if state.get('time_limit_seconds','unset') is None and watching:break
            if new.poll() is not None or newwatch.poll() is not None:raise RuntimeError('Replacement process exited during handover')
            time.sleep(.1)
        assert state.get('time_limit_seconds','unset') is None and watching
        assert fields(old)[0]=='T'
        for worker in worker_ids:
            assert identity(worker['pid'])==worker['start_ticks'], 'A solver rank restarted during handover'
        snapshot=RUN/'sources_after_time_limit_removal'
        for name in ['scripts/run_glass_h2_rs02.py','scripts/handover_glass_h2_monitor.py','configs/glass_h2_rs02.json']:
            p=snapshot/name;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,p)
        amendment=dict(at=started_at,authorization='Owner explicitly requested removal of the 12-hour time limit.',time_limit_seconds=None,
            original_controller_pid=old,original_controller_state='STOPPED until original solver exits; retained as parent to preserve exit status',
            controller_pid=new.pid,watcher_pid=newwatch.pid,solver_pid=solver,unchanged_solver_workers=worker_ids,
            memory_protections='Unchanged: 48 GiB per-rank address-space limits; 64 GiB analysis address-space limit and 64 GiB host available-memory reserve.',
            timing_and_memory='Whole-launcher elapsed time reconstructed from original process start. RSS peak recorded only after handover; original-monitor peak not recovered.',
            source_sha256={str(p.relative_to(snapshot)):hashlib.sha256(p.read_bytes()).hexdigest() for p in snapshot.rglob('*') if p.is_file()})
        save(RUN/'monitor_handover.json',amendment)
        print(json.dumps(amendment,indent=2))
    except BaseException:
        if newwatch is not None and newwatch.poll() is None:newwatch.kill();newwatch.wait()
        if new is not None and new.poll() is None:new.kill();new.wait()
        save(RUN/'controller.json',original)
        save(RUN/'notification_config.json',config | dict(controller_pid=old,controller_start_ticks=original['start_ticks']))
        os.kill(old,signal.SIGCONT)
        if watcher_killed:
            subprocess.Popen([sys.executable,str(ROOT/'scripts/notify_simulation_completion.py'),'--config',str(RUN/'notification_config.json')],cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        else:
            os.kill(watcher,signal.SIGCONT)
        raise


if __name__=='__main__':
    main()
