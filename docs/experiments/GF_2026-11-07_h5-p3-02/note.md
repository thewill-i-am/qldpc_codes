# Requested 5 um glass-stack p3 attempt

**Outcome: FAIL.**

This is a new owner-authorized local mesh rebuild and resource-feasibility attempt. Historical failed attempts and workstation results remain unchanged.

The near-edge mesh length changes from 12 to 5 um. The 20 um fine-band width, 250 um far size, original vertical layers, physical stack, numerical exterior, terminals, material parameters, EJ and static Hamiltonian are fixed. The actual Palace configuration retains p3, six MPI ranks, one thread per rank, Tol=1e-10, MaxIts=200, Jacobi estimator and AMR off.

The exact topology forecast is 327,624 mesh vertices, 1,878,180 tetrahedra and 8,582,770 global H1 p3 DoF. Linear H1 scaling of measured h12/p3 cost suggests 50.99 GiB summed RSS and 4051 s; these are illustrative planning scenarios, not bounds.

The Palace worker runs in a separate systemd user service with kernel-enforced MemoryMax=42 GiB, MemorySwapMax=0 and OOMPolicy=kill. The controller and notification watcher are in separate services. The previous software-only monitor did not protect the h4 attempt; this new mechanism was verified using an isolated 32 MiB test that was killed by its own cgroup limit while the controller survived. Host available-memory reserve: 3 GiB.

Measured launcher interval: **92.62 s**. Sampled peak summed process-tree RSS: **38.601 GiB**. Stop reason: **OS-enforced solver cgroup memory limit**.

The attempt did not produce an admitted complete result: `Execution failed: OS-enforced solver cgroup memory limit; see retained logs`.

Any partial fields and terminal outputs remain raw diagnostics. They are not a completed capacitance extraction or convergence conclusion. No automatic mesh or solver substitution follows.

Large meshes and fields remain in the matching ignored results/glass_convergence directory. Compact registration, audit, solver logs, configuration, source snapshots and result hashes are preserved here. Sampled summed RSS counts shared pages per process and is not unique physical memory or a certified peak. No stochastic sampling or physical-QEC validation is claimed. The requested old-machine venv is absent; the existing repository venv is used without additional dependency changes.
