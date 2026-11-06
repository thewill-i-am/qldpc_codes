#!/usr/bin/env python3
"""Run the preregistered seeded Phase 0 logical-error arms."""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np
import stim
from qldpc.decoders import SinterDecoder


def wilson_interval(failures: int, shots: int) -> tuple[float, float]:
    z = 1.959963984540054
    estimate = failures / shots
    denominator = 1 + z * z / shots
    center = (estimate + z * z / (2 * shots)) / denominator
    radius = z * math.sqrt(estimate * (1 - estimate) / shots + z * z / (4 * shots * shots)) / denominator
    return center - radius, center + radius


def run_arm(
    circuit: stim.Circuit,
    dem: stim.DetectorErrorModel,
    decoder: SinterDecoder,
    seeds: list[int],
    shots: int,
) -> list[dict[str, object]]:
    compiled = decoder.compile_decoder_for_dem(dem)
    results = []
    for seed in seeds:
        detectors, observables = circuit.compile_detector_sampler(seed=seed).sample(
            shots=shots, separate_observables=True, bit_packed=True
        )
        predicted = compiled.decode_shots_bit_packed(detectors)
        failures = np.any(observables ^ predicted, axis=1)
        failure_count = int(np.sum(failures))
        ci_low, ci_high = wilson_interval(failure_count, shots)
        results.append({
            "seed": seed,
            "shots": shots,
            "failures": failure_count,
            "estimate": failure_count / shots,
            "ci95_low": ci_low,
            "ci95_high": ci_high,
        })
    return results


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--shots", type=int, default=5000)
    parser.add_argument("--seed-offset", type=int, default=0)
    parser.add_argument("--primary-seeds", nargs=2, type=int)
    parser.add_argument("--secondary-seeds", nargs=2, type=int)
    parser.add_argument("--control-seeds", nargs=2, type=int)
    parser.add_argument("--artifact-directory", default="confirmation")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--metrics-output", type=Path)
    args = parser.parse_args()
    base = args.run_dir / args.artifact_directory
    primary = stim.Circuit.from_file(str(base / "primary_circuit.stim"))
    primary_dem = stim.DetectorErrorModel.from_file(str(base / "primary_dem.stim"))
    control = stim.Circuit.from_file(str(base / "control_circuit.stim"))
    control_dem = stim.DetectorErrorModel.from_file(str(base / "control_dem.stim"))
    decoder_config = json.loads((base / "decoders.json").read_text(encoding="utf-8"))
    sinter_settings = decoder_config["sinter_settings"]
    primary_decoder = SinterDecoder(
        **sinter_settings, **decoder_config["primary"]["constructor_kwargs"]
    )
    secondary_decoder = SinterDecoder(
        **sinter_settings, **decoder_config["secondary"]["constructor_kwargs"]
    )
    primary_seeds = args.primary_seeds or [1001 + args.seed_offset, 1002 + args.seed_offset]
    secondary_seeds = args.secondary_seeds or [2001 + args.seed_offset, 2002 + args.seed_offset]
    control_seeds = args.control_seeds or [3001 + args.seed_offset, 3002 + args.seed_offset]
    arms = {
        "primary_si1000_bp_osd": run_arm(
            primary,
            primary_dem,
            primary_decoder,
            primary_seeds,
            args.shots,
        ),
        "primary_si1000_bp_lsd": run_arm(
            primary,
            primary_dem,
            secondary_decoder,
            secondary_seeds,
            args.shots,
        ),
        "generic_depolarizing_bp_osd": run_arm(
            control,
            control_dem,
            primary_decoder,
            control_seeds,
            args.shots,
        ),
    }
    output = {
        "outcome": "X-basis memory failure after three syndrome rounds; a shot fails if any of the two decoded logical observables is wrong",
        "shots_per_repeat": args.shots,
        "arms": arms,
    }
    text = json.dumps(output, indent=2) + "\n"
    if args.output:
        if args.output.exists():
            raise SystemExit(f"refusing to overwrite immutable output: {args.output}")
        args.output.write_text(text, encoding="utf-8")
    if args.metrics_output:
        if args.metrics_output.exists():
            raise SystemExit(f"refusing to overwrite immutable output: {args.metrics_output}")
        with args.metrics_output.open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(("run_id", "arm_id", "estimate", "units", "uncertainty", "status"))
            for arm, repeats in arms.items():
                for repeat in repeats:
                    writer.writerow((
                        args.run_dir.name,
                        f"{arm}-seed-{repeat['seed']}",
                        f"{repeat['estimate']:.8f}",
                        "X-basis memory any-observable failure rate per three-round experiment",
                        f"95% Wilson CI [{repeat['ci95_low']:.8f};{repeat['ci95_high']:.8f}]; {repeat['failures']}/{repeat['shots']}",
                        "PASS",
                    ))
    print(text, end="")


if __name__ == "__main__":
    main()
