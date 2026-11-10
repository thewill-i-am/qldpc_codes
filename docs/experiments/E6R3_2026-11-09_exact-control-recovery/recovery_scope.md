# Recovery and cumulative resource scope

Scientific status: `PASS_DECLARED_TWO_BLOCK_TRANSFER`.

Cumulative active execution: **22272.502 s / 28800 s**. Predecessor: 13250.816 s; recovery: 9021.686 s.

E6R2 closed at its 9000 s/job limit after two complete full-arm L9 results. Those arrays are reused exactly. E6R3 prospectively validates exact pair factorization for the already disconnected no-parasitic Hamiltonian and retries only the missing full-arm L11 reference under a new 12000 s/job ceiling. No aggregate time extension or scientific tolerance relaxation is applied. The unchanged eight-hour limit includes both campaigns, not eight hours for each.

The generated main report uses the owner-wide 28800 s reference; `closure.json` states the stricter recovery-only remainder. `AGGREGATE_CLOSURE.json` is the cumulative certificate. Time/basis numerical variations remain observed probes, and full G6 remains open.
