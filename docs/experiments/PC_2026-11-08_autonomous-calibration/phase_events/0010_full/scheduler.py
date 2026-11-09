"""Equivalent bounded pool with incremental disk accounting, avoiding full-tree polling."""

from concurrent.futures import wait,FIRST_COMPLETED
import os
from pathlib import Path
import time

from pulse_calibration_pool import BoundedPool,memory_available,process_rss
from pulse_calibration_worker import canonical,load,save,sha,run_job


def dispatch(payload):
    if payload['job']['kind'] in ('four_confirmation','stationary_profile'):
        from pulse_full_worker import run_full
        return run_full(payload)
    return run_job(payload)


def inventory(path):
    """One scandir traversal; no following symlinks or per-entry Path.rglob stats."""
    size=jobs=0
    stack=[Path(path)]
    while stack:
        directory=stack.pop()
        if not directory.exists():
            continue
        for entry in os.scandir(directory):
            if entry.is_dir(follow_symlinks=False):
                stack.append(Path(entry.path))
            elif entry.is_file(follow_symlinks=False):
                try:
                    size+=entry.stat(follow_symlinks=False).st_size
                    jobs+=entry.name=='definition.json'
                except FileNotFoundError:
                    pass
    return size,jobs


class IncrementalPool(BoundedPool):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.disk_bytes,self.defined_jobs=inventory(self.run)

    def batch(self,jobs,label):
        started=time.monotonic()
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
                    raise ValueError('Completed job mismatch')
                digest=directory/'result_digest.json'
                if not digest.exists():
                    attempts=sorted((directory/'attempts').glob('*/result.json'))
                    if not attempts or sha(attempts[-1])!=sha(path):
                        raise ValueError('Cannot recover unsealed result')
                    save(digest,dict(sha256=sha(path),recovered_after_completed_attempt=True))
                if sha(path)!=load(digest)['sha256']:
                    raise ValueError('Completed result checksum mismatch')
                results[index]=row
                resumed+=1
                continue
            if not directory.exists():
                if self.defined_jobs>=self.plan['limits']['maximum_jobs']:
                    raise RuntimeError('Registered global job ceiling reached')
                directory.mkdir(exist_ok=False)
                definition=directory/'definition.json'
                save(definition,dict(job=job,source_signature=self.signature,job_id=identity))
                self.disk_bytes+=definition.stat().st_size
                self.defined_jobs+=1
            pending.append((index,job,directory,inventory(directory)[0]))
        running={}
        cursor=0
        busy={}
        simulated=0
        next_disk_check=time.monotonic()
        try:
            while running or cursor<len(pending):
                now=time.monotonic()
                if self.deadline is not None and now>=self.deadline:
                    raise TimeoutError('Registered active campaign allowance exhausted')
                while cursor<len(pending) and len(running)<self.workers:
                    if memory_available()<self.plan['parallel']['host_memory_reserve_GiB']*1024**3:
                        if not running:
                            raise MemoryError('Host memory reserve prevents next job')
                        break
                    index,job,directory,old_bytes=pending[cursor]
                    future=self.executor.submit(dispatch,dict(run=str(self.run),plan=self.plan,job=job,
                        directory=str(directory),source_signature=self.signature))
                    running[future]=(index,time.monotonic(),directory,old_bytes)
                    cursor+=1
                processes=list((getattr(self.executor,'_processes',None) or {}).values())
                rss=sum(process_rss(process.pid) for process in processes)
                total=rss+process_rss(os.getpid())
                self.peak_aggregate=max(self.peak_aggregate,rss)
                self.peak_parent_and_workers=max(self.peak_parent_and_workers,total)
                if total>self.memory_budget:
                    raise MemoryError('Measured conservative aggregate RSS limit reached')
                for _,launched,_,_ in running.values():
                    if now-launched>self.plan['limits']['seconds_per_job']:
                        raise TimeoutError('Per-job wall limit reached')
                if now>=next_disk_check:
                    active_growth=sum(max(0,inventory(directory)[0]-old_bytes) for _,_,directory,old_bytes in running.values())
                    if self.disk_bytes+active_growth>self.plan['limits']['disk_MiB']*1024**2:
                        raise OSError('Aggregate campaign output budget reached')
                    next_disk_check=now+1
                done,_=wait(running,timeout=.05,return_when=FIRST_COMPLETED) if running else ([],[])
                for future in done:
                    index,_,directory,old_bytes=running.pop(future)
                    row=future.result()
                    results[index]=row
                    self.disk_bytes+=max(0,inventory(directory)[0]-old_bytes)
                    busy[row['pid']]=busy.get(row['pid'],0)+row['worker_wall_seconds']
                    simulated+=len(row.get('history',[]))-row.get('cache_hits',0)
                    if row['status']!='PASS':
                        raise RuntimeError(f"Job failed at {directory}: {row.get('error')}")
        except Exception:
            self._stop()
            raise
        elapsed=time.monotonic()-started
        # Reconcile once per batch to include controller reports/source files as
        # well as worker outputs; this is not the old once-per-poll full-tree scan.
        self.disk_bytes,self.defined_jobs=inventory(self.run)
        if self.disk_bytes>self.plan['limits']['disk_MiB']*1024**2:
            raise OSError('Campaign output budget reached at reconciliation')
        return results,dict(label=label,workers=self.workers,BLAS_threads_per_worker=self.threads,
            jobs=len(jobs),jobs_reused=resumed,wall_seconds=elapsed,
            jobs_per_minute=60*(len(jobs)-resumed)/elapsed if elapsed else 0,
            scalar_evaluations=sum(len(row.get('history',[])) for row in results),newly_simulated_scalar_evaluations=simulated,
            estimated_startup_scheduling_IO_seconds=max(0,elapsed-max(busy.values(),default=0)),
            overhead_note='Wall minus max accumulated worker job time; startup/dispatch/I/O/imbalance estimate, not isolated scheduler cost',
            sampled_peak_worker_sum_RSS_bytes=self.peak_aggregate,sampled_peak_parent_plus_workers_RSS_bytes=self.peak_parent_and_workers,
            memory_note='Sampled summed RSS, conservative for shared pages, not a certified exact physical peak',
            scheduler_variant='Incremental active-job disk monitor with full reconciliation once per batch',
            measured_campaign_output_bytes=self.disk_bytes,
            deterministic_job_ids=[canonical(dict(job=job,source=self.signature)) for job in jobs])
