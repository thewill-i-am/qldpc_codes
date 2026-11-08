# Part 5 Initial Attempt — Retained File-Handling Failure

The first registered attempt completed the static spectrum/flux scan and the
bounded control selection. Its first four-mode CZ propagation then failed while
creating the result directory: the `cases/` parent had not been created. No
successful four-mode case map was exported by this attempt. The numerical state
calculation had reached output handling; no physical or numerical parameter was
changed to conceal the error.

The runner now creates the case hierarchy before propagation, and an integration
test exercises this situation. Source snapshots, command logs, static/control
outputs and the original failed summary are preserved here. Total measured active
time was 40.132 s. The corrected, separately registered attempt is
[E5_2026-11-08_nominal-dynamics-02](../E5_2026-11-08_nominal-dynamics-02/note.md).

This failure record is not rewritten as successful and is not numerical or gate
validation evidence. The compact export manifest excludes this later report.
