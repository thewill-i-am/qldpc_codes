#!/usr/bin/env bash
# From the retune worktree root: bash experiments/leakage_retune/by_gap/d100/reproduce.sh [score|train]
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
ulimit -v 3145728
py=(taskset -c 4 /home/aguilw/quantum-metal/.venv/bin/python -B)
stock=experiments.leakage_retune.screen.train
mod=experiments.leakage_retune.by_gap.d100
here=experiments/leakage_retune/by_gap/d100
pilot=experiments/leakage_retune/screen/pilots/gap100_short.json
d=results/leakage_retune/screen/d100

if [[ ${1:-score} == score ]]; then
    exec "${py[@]}" -m "$stock" score --gap 100 --candidate "$here/candidate.json" --ramp-steps 256 --iq-dt .25 --knots 41 --out "${d}_replay_$(date -u +%Y%m%dT%H%M%SZ)"
fi
[[ $1 == train && ! -e ${d}_shortorbit ]] || { >&2 printf '%s\n' 'Full reproduction needs a clean results namespace; do not overwrite the receipts.'; exit 1; }
# The pre-existing 100 um commissioning joint100/joint_library.json seeds g0.
"${py[@]}" -m "$stock" orbit --gap 100 --candidate "$pilot" --ramp-steps 128 --seed 701 --evals 1025 --out "${d}_shortorbit"
"${py[@]}" -m "$stock" train --gap 100 --family all --candidate "$pilot" --ramp-steps 128 --iterations 18 --evals 790 --seconds 360 --radius 1.5 --goal .99015 --penalty 6 --out "${d}_local"
"${py[@]}" -m "$mod.search" --start "${d}_local/candidate.json" --name adaptive --generations 6 --n 175 --grids 150 --steps 96
"${py[@]}" -m "$mod.polish" --lib "${d}_adaptive" --name multi --count 7 --it 11 --radius 1.65 --goal .99035 --penalty 10 --steps 96 --seconds 160
"${py[@]}" -m "$mod.search" --start "${d}_multi/candidate.json" --name fringes --generations 3 --n 180 --grids 850 --steps 48 --dense
"${py[@]}" -m "$mod.hybrid" --name hybrid --start "${d}_fringes/candidate.json"
"${py[@]}" -m "$mod.balance" --name balance --start "${d}_hybrid/mean.json" --iterations 22 --seconds 260 --weight 12 --goal .99009 --penalty 7 --radius 1.2
"${py[@]}" -m "$mod.touchup" --mean "${d}_balance/bestmean.json" --worst "${d}_hybrid/candidate.json" --seconds 120
# Per-trial waveforms in the receipts disambiguate machine-dependent time stops.
"${py[@]}" -m "$mod.freeze" --name freeze "${d}_local/candidate.json" "${d}_adaptive/candidate.json" "${d}_multi/candidate.json" "${d}_fringes/candidate.json" "${d}_hybrid/feasible.json" "${d}_hybrid/mean.json" "${d}_hybrid/candidate.json" "${d}_balance/bestmean.json" "${d}_balance/candidate.json" "${d}_touchup/threshold_best.json" "${d}_touchup/candidate.json"
