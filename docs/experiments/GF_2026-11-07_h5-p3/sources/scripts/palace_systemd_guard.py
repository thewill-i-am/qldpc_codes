"""Run Palace in a separate systemd memory cgroup; keep controller outside it."""

import os
from pathlib import Path
import subprocess
import time

from run_glass_workstation import ROOT, available, now, write


def cgroup_rss(path):
    pids = set()
    for file in path.glob("**/cgroup.procs"):
        try:
            pids.update(map(int,file.read_text().split()))
        except OSError:
            pass
    total = 0
    for pid in pids:
        try:
            total += int(Path(f"/proc/{pid}/statm").read_text().split()[1])*os.sysconf("SC_PAGE_SIZE")
        except (OSError,ValueError):
            pass
    return total


def execute_guarded(run, name, command, plan):
    unit=plan["systemd"]["worker_unit"]
    full=["systemd-run","--user","--wait","--pipe",f"--unit={unit}",
        f"--property=MemoryMax={plan['systemd']['memory_max_gib']}G", "--property=MemorySwapMax=0",
        "--property=OOMPolicy=kill","--property=KillMode=control-group",f"--property=WorkingDirectory={ROOT}",
        "--setenv=OMP_NUM_THREADS=1","--setenv=OPENBLAS_NUM_THREADS=1","--setenv=MKL_NUM_THREADS=1",*command]
    started=time.monotonic()
    peak_rss=peak_memory=0
    reason=None
    cgroup=None
    with (run/f"{name}.stdout.log").open("x") as out,(run/f"{name}.stderr.log").open("x") as err:
        process=subprocess.Popen(full,cwd=ROOT,stdout=out,stderr=err,start_new_session=True)
        write(run/f"{name}.started.json",dict(at=now(),pid=process.pid,command=full,worker_unit=unit))
        while process.poll() is None:
            if cgroup is None:
                value=subprocess.run(["systemctl","--user","show",unit,"--property=ControlGroup","--value"],capture_output=True,text=True).stdout.strip()
                if value.startswith("/"):
                    cgroup=Path("/sys/fs/cgroup"+value)
                    write(run/"worker_cgroup.json",dict(path=str(cgroup),unit=unit,memory_max_bytes=int((cgroup/"memory.max").read_text()),memory_swap_max_bytes=int((cgroup/"memory.swap.max").read_text())))
            if cgroup is not None:
                try:
                    peak_rss=max(peak_rss,cgroup_rss(cgroup))
                    peak_memory=max(peak_memory,int((cgroup/"memory.current").read_text()),int((cgroup/"memory.peak").read_text()))
                except OSError:
                    pass
            if time.monotonic()-started>plan["limits"]["seconds_per_solve"]:
                reason="registered wall-time limit"
            elif available()<plan["limits"]["minimum_host_available_gib"]*1024**3:
                reason="host memory reserve"
            if reason:
                subprocess.run(["systemctl","--user","stop",unit],check=False)
                break
            time.sleep(.5)
        code=process.wait()
    journal=subprocess.run(["journalctl","--user","-u",unit,"--no-pager"],capture_output=True,text=True).stdout
    (run/"worker_systemd_journal.log").write_text(journal)
    if "oom-kill" in journal or "OOM killer" in journal:
        reason="OS-enforced solver cgroup memory limit"
    result=dict(command=full,returncode=code,status="PASS" if code==0 and reason is None else "FAIL",stop_reason=reason,
        wall_seconds=time.monotonic()-started,peak_process_group_RSS_bytes=peak_rss,peak_cgroup_memory_bytes=peak_memory,
        sampling_interval_seconds=.5,note="Summed RSS is sampled over cgroup member processes; cgroup memory includes charged file cache. Solver has a separate kernel-enforced memory limit, outside controller and notification service.")
    write(run/f"{name}.execution.json",result)
    if result["status"]!="PASS":
        raise RuntimeError(f"Execution failed: {reason or code}; see retained logs")
    return result
