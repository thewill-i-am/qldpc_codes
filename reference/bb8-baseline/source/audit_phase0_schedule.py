#!/usr/bin/env python3
"""Summarize Stim TICK depth and concurrent two-qubit operations."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import stim


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("circuit", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    circuit = stim.Circuit.from_file(str(args.circuit)).flattened()
    instructions_per_tick: list[int] = []
    concurrent_pairs: list[int] = []
    instructions = pairs = 0
    for instruction in circuit:
        if instruction.name in {"CX", "CY", "CZ", "SWAP"}:
            instructions += 1
            pairs += len(instruction.targets_copy()) // 2
        if instruction.name == "TICK":
            instructions_per_tick.append(instructions)
            concurrent_pairs.append(pairs)
            instructions = pairs = 0
    result = {
        "tick_count": len(instructions_per_tick),
        "two_qubit_gate_instructions_per_tick": instructions_per_tick,
        "concurrent_two_qubit_gate_pairs_per_tick": concurrent_pairs,
        "max_concurrent_two_qubit_gate_pairs": max(concurrent_pairs, default=0),
        "max_two_qubit_gate_instructions_per_tick": max(instructions_per_tick, default=0),
        "source": str(args.circuit),
    }
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
