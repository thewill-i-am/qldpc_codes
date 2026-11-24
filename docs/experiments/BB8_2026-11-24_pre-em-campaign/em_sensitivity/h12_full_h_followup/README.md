# Archived h12/p3 fixed-control follow-up

The [write-once registration](registration.json) was sealed before any new dynamics. It fixes the h12/p3 input to the [workstation extraction](../../../GC_2026-11-07_workstation-02/cases/h12_p3/result.json), and h2/p3 to the [canonical matrix](../../../../../data/em/bb8_glass_h2_p3_final.json) and cycle 1 of the archived [same-step ML job](../../../ML_2026-11-09_coherent-memory-loop/jobs/3922d7f934aa2fb54483e1e330cb203ca4f8d87ffb41fabdf370de20db6f30d5/result.json) and [finer-step ML job](../../../ML_2026-11-09_coherent-memory-loop/jobs/dadcac0f6d5e022a63da58c91185fb1dd9e9ab02534009f00b7b253d6948c60a/result.json). File and dependency digests and the exact physical controls are in the registration. The sole attempt used private byte-checked copies of the existing kernels. It ran h12/p3 only, with no new Palace work, h2/p3 propagation, or standalone repetition of the previous 80 ns experiment.

## Admission

The historical h2 full-arm L9/N22/dt=0.0125 ns job took 1,390.34 s **for three cycles**, with shared eigensystem setup; peak RSS was 489,508 KiB. All five constant segments of its first cycle accelerated. This made a single-cycle follow-up worth checking, but did not predict performance on the current Ryzen 5 PRO 7535U host or establish h12 tail eligibility. The non-propagating local-exponential/tensor benchmark and metadata used 9.24 s. The preregistered conservative forecast was 1,596.17 s for both CNOTs, above the 1,200 s active cap, and 818.08 s for the first-CNOT prefix. The sole attempt was consequently admitted through the first complete CNOT at 1473.1307469348549 ns (933.1307469348549 ns from the common 540 ns origin, before the 10 ns post-CNOT idle). The fixed cap was one BLAS thread and 4 GiB hard address space.

The evolution starts from each matrix's native idle dressed embedding with the same binary-label and phase convention, keeping all sixteen columns and all six interactions. The archived h2 waveform's coefficient of each `n_i` is frozen, compensating the h12 `n01` normalization of the IQ API. The h2 isolated frequencies and archived virtual-Z phases define the common frame; there is no refit, leakage renormalization, or change to pulse timing.

## Result at the first CNOT boundary

The single admitted prefix finished in **221.90 active wall seconds**, with **229,444 KiB peak RSS**. All seven checkpoints passed the working isometry guard; the maximum defect was `3.49e-11`. The first CZ plateau used the registered residual-controlled acceleration with 256 vectors and computed state-error estimate `1.43e-6` against the unchanged `1e-5` criterion. The estimate is for that segment of the retained Hamiltonian, not an error bar on the CNOT contrast. The read-only review reproduced the common-frame h2 full-motif archive map exactly at the stored precision and checked each h2 prefix timestamp and leakage against its saved diagnostic. It took 1.61 s.

| Metric at 1473.1307 ns, target CNOT(X0,D4) | Archived h2/p3, same step | New h12/p3 | h12 − h2 |
|---|---:|---:|---:|
| Average four-mode target overlap, common prefix frame | 39.6000% | 7.0317% | −32.5683 pp |
| Mean correct dressed-basis output probability, without postselection | 99.8503% | 49.4494% | −50.4009 pp |
| Average leakage | 0.1051% | 1.6844% | +1.5792 pp |
| Worst leakage | 0.3442% | 6.6793% | +6.3351 pp |

The first line uses the accumulated frame at the prefix, before its following virtual-Z correction and final block output angles. It is not the nominal full-motif overlap. The basis output probability is insensitive to diagonal phase conventions and still changes by 50.4 percentage points, so the prefix contrast is not only a reference-phase effect. Leakage was similar at the start of the first CZ hold and separated by its end. This localizes where the leakage differences became visible along these particular controls; it does not identify a unique mechanism or isolate build from mesh.

The admission forecast was conservative relative to the measured prefix, but the preregistered stopping point was honored. The unrun interval is 1473.1307469348549–2571.735662024877 ns (post-CNOT idle, second CNOT, and final frame). A separately authorized same-numerics continuation can start from the complete checkpoint, preserving absolute times, accumulated phase offsets, and the original 540 ns carrier/reference origin. Compare that endpoint with the existing nominal full-motif maps. Independent h12 timestep and basis checks require whole-prefix evolution at their respective settings. Matrix/build and other EM margins, the scheduled leakage-aware interface, and matched-marginal closure would still be required before a decoded comparison. No exact or sampled logical rates were evaluated.

## Run and review paths

- Attempt: `results/bb8_archived_em_h12_followup/attempt-01/` (ignored, write-once). The acquisition writes complete unprojected state and embedding NPZs, one per completed control boundary, alongside a checkpoint ledger, numerical residuals, and supervisor status. Partial writes, time limits, and failures are retained.
- Runner: [`scripts/bb8_archived_h12_followup.py`](../../../../../scripts/bb8_archived_h12_followup.py), modes `register` and `launch`; an existing attempt blocks replay.
- Readback: [`scripts/bb8_archived_h12_followup_review.py`](../../../../../scripts/bb8_archived_h12_followup_review.py). This projects the saved h12 and hash-verified historical h2 checkpoints into the declared common frame and checks the h2 frame against the archived full-motif endpoint. It does not propagate either arm. Use `--publish` once to write the compact results, or omit it for read-only JSON.
- Compact output: [`review.json`](review.json) and [`matched_boundaries.csv`](matched_boundaries.csv).
- Complete raw prefix endpoint: `results/bb8_archived_em_h12_followup/attempt-01/boundary-07.npz`, SHA-256 `b3a45186a913f06e4f76cec0a18c018f9201b43325c2d6f5c6b97d1d055fb6f9`. It contains all sixteen unprojected columns, the idle embedding, raw and common-frame maps, basis labels, target, absolute endpoint time and accumulated frame offsets. There is no `endpoint.npz` for a completed full motif.

The original nominal overlap/leakage aspirations (`≥0.99`, `≤0.001` average and worst), `1e-9` working isometry guard, and failed/not-run EM gates were not relaxed. Even a completed prefix is a single numerical reference for a finite motif, without h12 time, basis, or EM margins. It does not admit a physical two-CNOT gate, channel, decoder, or spacing claim.
