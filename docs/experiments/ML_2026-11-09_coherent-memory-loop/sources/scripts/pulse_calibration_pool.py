"""Bounded spawn pools, per-job resume and conservative aggregate-memory monitoring."""

from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED
from datetime import datetime, timezone
import importlib.util
import json
import multiprocessing
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import time

from pulse_calibration_worker import initialize, run_job, canonical, load, save, sha


def memory_available():
    values=dict(line.split(':',1) for line in Path('/proc/meminfo').read_text().splitlines())
    return int(values['MemAvailable'].split()[0])*1024


def process_rss(pid):
    try:
        values=dict(line.split(':',1) for line in Path(f'/proc/{pid}/status').read_text().splitlines() if ':' in line)
        return int(values.get('VmRSS','0 kB').split()[0])*1024
    except (OSError,ValueError):
        return 0


def hardware_profile():
    cpu=json.loads(subprocess.check_output(['lscpu','--json'],text=True))['lscpu']
    values={row['field'].rstrip(':'):row['data'] for row in cpu}
    logical=os.cpu_count() or 1
    physical=int(values.get('Core(s) per socket',logical))*int(values.get('Socket(s)',1))
    gpu=shutil.which('nvidia-smi')
    if gpu is None and Path('/usr/lib/wsl/lib/nvidia-smi').exists():
        gpu='/usr/lib/wsl/lib/nvidia-smi'
    gpu_result=None
    if gpu:
        completed=subprocess.run([gpu,'--query-gpu=name,memory.total','--format=csv,noheader'],text=True,capture_output=True,timeout=15)
        gpu_result=dict(returncode=completed.returncode,stdout=completed.stdout,stderr=completed.stderr)
    # A separate short process observes actual numerical-library threading without
    # importing BLAS in the parent before workers get their own thread settings.
    code="import json,numpy,scipy; from contextlib import redirect_stdout; import io; s=io.StringIO();\nwith redirect_stdout(s): numpy.show_config()\ntry:\n import threadpoolctl; pools=threadpoolctl.threadpool_info()\nexcept ImportError: pools='threadpoolctl unavailable'\nprint(json.dumps(dict(numpy=numpy.__version__,scipy=scipy.__version__,config=s.getvalue(),threadpools=pools)))"
    numerical=subprocess.run([os.sys.executable,'-c',code],text=True,capture_output=True,timeout=30)
    return dict(at=datetime.now(timezone.utc).isoformat(),logical_CPUs=logical,physical_CPUs=physical,
        cpu_affinity=sorted(os.sched_getaffinity(0)),lscpu=values,available_RAM_bytes=memory_available(),
        process_limits={name:list(resource.getrlimit(getattr(resource,name))) for name in ('RLIMIT_AS','RLIMIT_CPU','RLIMIT_FSIZE','RLIMIT_NOFILE')},
        inherited_thread_environment={name:os.environ.get(name) for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS')},
        numerical_environment=json.loads(numerical.stdout) if numerical.returncode==0 else dict(error=numerical.stderr),
        GPU_probe=gpu_result,GPU_device_interface_present=Path('/dev/dxg').exists(),
        optional_backends={name:importlib.util.find_spec(name) is not None for name in ('cupy','torch','jax')},
        compute_policy='Existing NumPy/SciPy CPU implementation. No new GPU backend or dependencies installed; GPU device presence alone is not a supported propagation backend.')


class BoundedPool:
    def __init__(self,run,plan,signature,workers=1,threads=1,root=None,expected_job_GiB=.2,deadline=None):
        self.run=Path(run)
        self.plan=plan
        self.signature=signature
        self.workers=workers
        self.threads=threads
        self.root=Path(root) if root else self.run/'jobs'
        self.root.mkdir(parents=True,exist_ok=True)
        available=memory_available()
        self.memory_budget=min(plan['parallel']['aggregate_memory_GiB']*1024**3,
            available*plan['parallel']['available_memory_fraction'])
        forecast=workers*expected_job_GiB*1024**3*plan['parallel']['memory_safety_factor']
        if forecast>self.memory_budget:
            raise MemoryError('Worker forecast exceeds the conservative aggregate budget')
        if workers*threads>len(os.sched_getaffinity(0)):
            raise ValueError('CPU oversubscription is not admitted')
        self.executor=ProcessPoolExecutor(max_workers=workers,mp_context=multiprocessing.get_context('spawn'),
            initializer=initialize,initargs=(threads,))
        self.peak_aggregate=0
        self.peak_parent_and_workers=0
        self.batch_index=0
        self.deadline=deadline

    def _stop(self):
        for process in list((getattr(self.executor,'_processes',None) or {}).values()):
            if process.is_alive():
                try:
                    os.killpg(process.pid,signal.SIGTERM)
                except ProcessLookupError:
                    pass
        self.executor.shutdown(wait=True,cancel_futures=True)

    def batch(self,jobs,label):
        started=time.monotonic()
        for key in ('maximum_jobs','seconds_per_job'):
            if key not in self.plan['limits']:
                raise ValueError('Missing registered scheduler limit')
        results=[None]*len(jobs)
        pending=[]
        resumed=0
        for index,job in enumerate(jobs):
            identity=canonical(dict(job=job,source=self.signature))
            directory=self.root/identity
            path=directory/'result.json'
            if path.exists():
                row=load(path)
                if row['job']!=job or row['source_signature']!=self.signature or row['status']!='PASS':
                    raise ValueError('Completed job does not match its deterministic definition')
                digest_path=directory/'result_digest.json'
                if not digest_path.exists():
                    attempts=sorted((directory/'attempts').glob('*/result.json'))
                    if not attempts or sha(attempts[-1])!=sha(path):
                        raise ValueError('Unsealed result cannot be recovered from its attempt record')
                    save(digest_path,dict(sha256=sha(path),recovered_after_completed_attempt=True))
                if sha(path)!=load(digest_path)['sha256']:
                    raise ValueError('Completed job checksum mismatch')
                results[index]=row
                resumed+=1
                continue
            if not directory.exists():
                if len(list(self.run.rglob('definition.json')))>=self.plan['limits']['maximum_jobs']:
                    raise RuntimeError('Registered job ceiling reached')
                directory.mkdir(exist_ok=False)
                save(directory/'definition.json',dict(job=job,source_signature=self.signature,job_id=identity))
            pending.append((index,job,directory))
        running={}
        cursor=0
        worker_busy={}
        try:
            while running or cursor<len(pending):
                if self.deadline is not None and time.monotonic()>=self.deadline:
                    raise TimeoutError('Registered active campaign allowance exhausted')
                if time.monotonic()-started>1 and int((time.monotonic()-started)*20)%20==0:
                    disk=sum(path.stat().st_size for path in self.run.rglob('*') if path.is_file())
                    if disk>self.plan['limits']['disk_MiB']*1024**2:
                        raise OSError('Registered campaign disk allowance exhausted')
                while cursor<len(pending) and len(running)<self.workers:
                    if memory_available()<self.plan['parallel']['host_memory_reserve_GiB']*1024**3:
                        if not running:
                            raise MemoryError('Insufficient available host memory for next job')
                        break
                    index,job,directory=pending[cursor]
                    payload=dict(run=str(self.run),plan=self.plan,job=job,directory=str(directory),source_signature=self.signature)
                    future=self.executor.submit(run_job,payload)
                    running[future]=(index,time.monotonic(),directory)
                    cursor+=1
                processes=list((getattr(self.executor,'_processes',None) or {}).values())
                total=sum(process_rss(process.pid) for process in processes)
                self.peak_aggregate=max(self.peak_aggregate,total)
                self.peak_parent_and_workers=max(self.peak_parent_and_workers,total+process_rss(os.getpid()))
                if total+process_rss(os.getpid())>self.memory_budget:
                    raise MemoryError('Measured aggregate memory exceeded scheduler budget')
                for future,(_,launched,_) in running.items():
                    if time.monotonic()-launched>self.plan['limits']['seconds_per_job']:
                        raise TimeoutError('Per-job wall limit reached')
                # Every submitted job is one of at most workers active jobs, not an
                # unbounded queue with unaccounted memory or waiting-time charges.
                done,_=wait(running,timeout=.05,return_when=FIRST_COMPLETED) if running else ([],[])
                for future in done:
                    index,_,directory=running.pop(future)
                    row=future.result()
                    results[index]=row
                    worker_busy[row['pid']]=worker_busy.get(row['pid'],0)+row['worker_wall_seconds']
                    if row['status']!='PASS':
                        raise RuntimeError(f"Job failed at {directory}: {row.get('error')}")
            elapsed=time.monotonic()-started
        except Exception:
            self._stop()
            raise
        measured=dict(label=label,workers=self.workers,BLAS_threads_per_worker=self.threads,
            jobs=len(jobs),jobs_reused=resumed,wall_seconds=elapsed,
            jobs_per_minute=60*(len(jobs)-resumed)/elapsed if elapsed else 0,
            scalar_evaluations=sum(len(row.get('history',[])) for row in results),
            newly_simulated_scalar_evaluations=sum(len(row.get('history',[]))-row.get('cache_hits',0) for row in results if row['pid'] in worker_busy),
            estimated_startup_scheduling_IO_seconds=max(0,elapsed-max(worker_busy.values(),default=0)),
            overhead_note='Wall minus maximum accumulated per-worker job time; includes startup/dispatch/I/O and imbalance, not an isolated scheduling microbenchmark',
            sampled_peak_worker_sum_RSS_bytes=self.peak_aggregate,
            sampled_peak_parent_plus_workers_RSS_bytes=self.peak_parent_and_workers,
            memory_note='Sampled summed RSS may double-count shared pages; not unique physical memory or an exact peak',
            deterministic_job_ids=[canonical(dict(job=job,source=self.signature)) for job in jobs])
        return results,measured

    def close(self):
        self.executor.shutdown(wait=True,cancel_futures=False)
