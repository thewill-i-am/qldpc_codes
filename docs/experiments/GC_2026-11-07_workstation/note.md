# Workstation setup attempts

This initial registration is superseded by `GC_2026-11-07_workstation-02`.
The first MPI launch failed because the sandbox prohibited local sockets; its
logs are preserved under `cases/h12_p2_sandbox_setup_failure` in the raw run.
The next h12/p2 launch successfully assembled and started solving with six MPI
ranks. It was deliberately interrupted before completion to correct resource
accounting: MPI ranks had their own process groups, so summing only the launcher's
process group omitted rank memory. The replacement runner sums the full process
tree. No completed extraction or scientific result is claimed from these setup
attempts. Original registration, source snapshots and logs remain preserved.
