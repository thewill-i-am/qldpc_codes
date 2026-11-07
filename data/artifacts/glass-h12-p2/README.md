# Exact Glass-Stack h12/p2 Reference

`reference.tar.gz` contains **45 original raw files**, including the exact saved
mesh and complete p2 outputs. Compressed size: **29,055,520 bytes (27.71 MiB)**.
This deliberate artifact transfer was requested by the owner so a second host
can retrieve the ignored raw reference. Ordinary generated outputs remain in
ignored `results/`; the bundle does not contain a solver or Python environment.

Archive SHA-256:

```text
5ca2b62bd2ae56d7d8abd9b0687f07d4915df80992f261264a39a7377b1761bd
```

Verify or restore from the repository root:

```bash
python3 scripts/package_glass_reference.py verify
python3 scripts/package_glass_reference.py restore
```

Both commands require only standard Python, not PyYAML or Palace. The archive and
all 45 members are SHA-256 checked. Restoration into an independent temporary
directory was exercised successfully; the existing project suite passed all
41 tests after the filesystem move. See
[server setup and solver location](../../../docs/GLASS_REFERENCE_TRANSFER.md).

The reference is a completed p2 extraction, not a validated converged matrix.
There is still no p3 extraction/comparison; the 2,269,540-DoF forecast exceeds
the existing 800,000-DoF guard. Asset availability does not change that decision.
