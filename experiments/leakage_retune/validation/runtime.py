"""Linux CLI setup. Call before importing any numerical libraries."""
import os
from pathlib import Path
import resource
import sys


def setup():
    sys.dont_write_bytecode = True
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here.parents[2] / 'src'))
    for var in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS', 'BLIS_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
        os.environ[var] = '1'
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    limits = (*resource.getrlimit(resource.RLIMIT_AS), 3*1024**3)
    cap = min(x for x in limits if x != resource.RLIM_INFINITY)
    resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
    return cap


def memory_peaks():
    # getrusage.ru_maxrss can include a larger launcher before execve. /proc
    # reports this process image's resident and virtual address high-water marks.
    rows = [s.split() for s in Path('/proc/self/status').read_text().splitlines()]
    return {key: int(next(row[1] for row in rows if row[0] == field)) for key, field in
            [('peak_rss_KiB', 'VmHWM:'), ('peak_virtual_KiB', 'VmPeak:')]}
