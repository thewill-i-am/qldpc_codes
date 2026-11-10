# E6R — Bounded reset/preparation transfer loop

Run `E6R_2026-11-09_reset-transfer` tests two frozen physical motifs separated by
an explicit ideal boundary: isolated-level X readout, unbiased leaked-level bit
assignment, complete all-level ground reset and an instantaneous lab-frame H01
on each ancilla. Data are neither projected nor redressed. Absolute carrier time
and accumulated software offsets continue from the first block; the physical
clock and frames are not restarted. This benchmark is not two BB8 syndrome rounds
or a measured reset/preparation model.

## Registered adaptive family

1. Reuse the full first-block states of both arms at the three saved numerical
   configurations. Construct one common data covariance basis from those first
   states only, including the projected higher-level references. Select the
   smallest rank in 4/8/12/16/20/25 with worst omitted-input gentle bound <=1e-6
   for the reference domain and <=1e-5 for the initial model domain. Test the
   lifted basis against higher-level first states too. If no reference rank
   qualifies, stop with a domain limitation; do not silently enlarge the family.
2. After reset/preparation, propagate this new reference domain through the
   second block with the complete accepted Hamiltonian, full/control arms and
   configurations (L9,dt=.0125), (L9,dt=.00625), (L11,dt=.0125). A 40 ns driven
   L9 pilot at dt=.025 precedes admission; forecast includes a safety factor two
   and 900 s/configuration eigensystem reserves. Measured caps override forecasts.
3. Compose the initial-domain first instrument and the new-domain second map.
   Retain first and second classical records and unnormalized coherent data.
   The first compression flag has an absent second record, not an invented
   measurement result. Second-output loss remains resolved by both records.
   Neither flag is postselection. The omitted first-state evolution is bounded
   analytically; it is not mislabeled as an explicitly propagated exact reference.
4. Test model-domain prefixes and output cutoffs 2/3/4/5/7/9, using complete
   omitted effects for uniform compression bounds. Keep the original reference
   rank fixed. No second-block output is used to train the input basis. No claim
   of an independently learned predictive generator is made: this is an explicit
   reference-derived composable interface test.
5. Compare all 6^4 initial product inputs for joint record probabilities and 52
   initial probes (16 basis plus 36 plus-ancilla/data products) for unnormalized
   quantum-record outputs. Check numerical time/basis variations against 2e-4,
   isometry against 1e-9, absolute working error against 1e-3 and resolved
   contrast error against 20% above 4e-4. Uniform compression statements are
   relative to the finite reference; numerical variations are observed probes.
6. If time fails, admit one L9 dt=.003125 pair. If the same-step L9/L11 basis
   comparison fails, admit one L11 dt=.00625 pair. Retain baseline failures.
   Conditional references keep their declared saved first-block states; separate
   first-block numerical variation from the newly refined second-block evolution.
   Stop after the registered family, success, concrete limitation or resource cap.

## Resource and evidence contract

At most 12 jobs, four active hours, 5400 s/job, 512 MiB raw output; two one-thread
workers, 8 GiB aggregate ceiling and 4 GiB host reserve. Source/input hashes and
snapshots are sealed before propagation. Every attempted job, numerical failure
and model cutoff remains in the record. Analysis-only revisions receive separate
source snapshots; physics kernels and registered worker bytes stay frozen.

This deterministic experiment has no shot count or statistical confidence
interval. It changes no accepted geometry, EM, physical controls, BB8 baseline or
decoder. A pass supports the declared two-block interface only; actual scheduled
BB8 windows, hardware calibration, general round reuse and full G6 remain separate
requirements. No Monte Carlo QEC, commit or push is part of the loop.

```bash
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python scripts/run_e6_reset_transfer.py register
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python scripts/run_e6_reset_transfer.py run
```
