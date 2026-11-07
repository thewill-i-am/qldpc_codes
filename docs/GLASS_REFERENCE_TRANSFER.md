# Glass h12/p2 Artifact Transfer and Host Setup

The exact h12/p2 raw reference is published in
`data/artifacts/glass-h12-p2/reference.tar.gz`, with per-file and archive SHA-256
in `manifest.json`. This is the current glass/top-ground stack, not the old p3
pilot. It includes the original Gmsh mesh, native Palace mesh/fields/indicator,
full p2 matrices, static-model results, configs, audits, logs and timings.

## Retrieve and verify on another server

```bash
git switch research/part-4-em-convergence
git pull --ff-only
python3 scripts/package_glass_reference.py verify
python3 scripts/package_glass_reference.py restore
```

The restore command needs only the Python standard library (no PyYAML, NumPy or
solver), verifies every member, and restores the original **repository-relative**
paths under ignored `results/`. It refuses to replace differing existing files.
Use `--root /absolute/path/to/repository` to select an existing destination root.
Only this h12/p2 case is bundled, not every raw GC case; the legacy whole-campaign
verifier still requires those other cases and original host paths. Use the bundle
manifest for this transferred reference rather than claiming that all original
campaign files are present on a new host.

The exact extracted mesh is:

```text
results/glass_convergence/GC_2026-11-06_glass-convergence/cases/h12_p2/export/layered.msh
SHA-256: 2597360b5e225e0a21c23401032c0ee074a9b97a98b5b7a71395a0325465560f
```

The original `config.json`, `registration.json` and `result.json` retain their
historical absolute paths and hashes. On another host, create a **new derived
configuration** using its absolute mesh/output paths; never rewrite the reference
files. A controlled p3 candidate changes only `Solver.Order` and the necessary
host/output paths, with all such relocation recorded separately. It is not a new
simulation result or an authorization to bypass existing admission limits.

## Python environment: missing PyYAML

For a fresh Linux server, create an isolated environment rather than altering a
shared interpreter:

```bash
python3 -m venv .venv-reference
.venv-reference/bin/python -m pip install -r environment/requirements-glass-reference.txt
.venv-reference/bin/python -c "import yaml, numpy, scipy, gmsh, shapely; print(yaml.__version__)"
```

`PyYAML` supplies `import yaml`. Gmsh can additionally require host system
libraries, such as `libGLU.so.1`; resolve those on the target host if its import
reports a missing system library. Full historical physics requirements remain
in `environment/requirements-physics.txt`. Package installation and target-host
compatibility have not been tested on the unspecified remote server.

## Palace location and portability

The original working solver is still on the **local WSL host**, at:

```text
/home/aguilw/spack/opt/spack/linux-zen2/palace-0.16.0-7o7hmnepcg22atxfvttz4lv22n6xt2j2/bin/palace
```

It is Palace **0.16.0**, changeset
`869ee5ced4850384410a7aeebc7c25f4c01be161`. That local path is **not a remote
server endpoint**. No SSH hostname, credentials or externally reachable solver
service has been configured. Its Spack installation and dependent shared libraries
are outside this repository; copying the wrapper/binary alone is insufficient.

On a different Linux host, install a compatible Palace build using the
[versioned Palace source](https://github.com/awslabs/palace/tree/v0.16.0) and its
[installation instructions](https://github.com/awslabs/palace/blob/v0.16.0/docs/src/install.md),
then provide that host's actual executable path, for example:

```bash
export PALACE_BIN=/actual/server/installation/bin/palace
"$PALACE_BIN" --version
```

Some historical research runners contain a frozen original Palace path and do
not read `PALACE_BIN`. Setting the variable does **not** make those runners
portable automatically. Use a separately registered launcher/configuration that
accepts the supplied executable path, preserving the historical runner snapshots.
No remote Palace installation or simulation has been performed in this transfer.

## Current project location and numerical admission

The full local project now resides on the Windows filesystem:

```text
C:\Users\aguilw\qldpc-correlated-noise
WSL view: /mnt/c/Users/aguilw/qldpc-correlated-noise
```

All 18,382 regular files and six symlink targets were verified against the source
before removing the WSL-resident project directory. `/home/aguilw/qldpc-correlated-noise`
is now a compatibility symlink to that Windows folder. Linux virtual environments
were preserved as files, not converted to native Windows environments. The solver
and shared QEC environment remain Linux installations outside the moved project.
On a WSL mount that reports all files executable, use `git -c core.filemode=false
status` to distinguish content changes from filesystem-mode differences without
changing repository configuration.

The exact-mesh p3 forecast remains **2,269,540 H1 DoF**, beyond the existing
800,000 guard. Uploading missing assets does not make that solve admissible.
The completed p2 reference exists; no p3 comparison result exists. Original G4
failures and blocked p3 admission remain unchanged.
