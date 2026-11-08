"""Resource regression: MPI descendants can create independent process groups."""

import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from run_glass_workstation import group_rss


def test_memory_monitor_includes_descendant_with_separate_process_group():
    code = "import os,sys; allocation=bytearray(32*1024**2); print(os.getpgrp(),flush=True); sys.stdin.read()"
    child = subprocess.Popen([sys.executable, "-c", code], start_new_session=True,
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        assert int(child.stdout.readline()) != os.getpgrp()
        parent_only = int(Path("/proc/self/statm").read_text().split()[1]) * os.sysconf("SC_PAGE_SIZE")
        assert group_rss(os.getpid()) >= parent_only + 30*1024**2
    finally:
        child.communicate(input="", timeout=5)
