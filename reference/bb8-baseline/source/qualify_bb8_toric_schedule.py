#!/usr/bin/env python3
"""Build and validate the Tomita-Svore schedule transferred to BB [[8,2,2]]."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
from itertools import product
from pathlib import Path
from typing import Iterator

import numpy as np
import stim
from sympy.abc import x, y

from qldpc.circuits import (
    DepolarizingNoiseModel,
    MeasurementRecord,
    QubitIDs,
    SI1000NoiseModel,
    SyndromeMeasurementStrategy,
    get_encoding_circuit,
    get_memory_experiment,
)
from qldpc.codes import BBCode
from qldpc.decoders import SinterDecoder
from qldpc.objects import Pauli


NOISE_P = 0.001
ROUNDS = 3
COMMON_DECODER_KWARGS = {
    "max_iter": 80,
    "bp_method": "product_sum",
    "ms_scaling_factor": 1.0,
    "schedule": "parallel",
    "omp_thread_count": 1,
}
PRIMARY_DECODER_KWARGS = {
    "with_BP_OSD": True,
    **COMMON_DECODER_KWARGS,
    "osd_method": "OSD_0",
    "osd_order": 0,
}
SECONDARY_DECODER_KWARGS = {
    "with_BP_LSD": True,
    **COMMON_DECODER_KWARGS,
    "random_schedule_seed": 0,
    "bits_per_step": 1,
    "lsd_method": "LSD_0",
    "lsd_order": 0,
    "always_run_lsd": False,
}
EXPECTED_X = np.array([
    [1, 0, 1, 0, 1, 1, 0, 0],
    [0, 1, 0, 1, 1, 1, 0, 0],
    [1, 0, 1, 0, 0, 0, 1, 1],
    [0, 1, 0, 1, 0, 0, 1, 1],
], dtype=int)
EXPECTED_Z = np.array([
    [1, 1, 0, 0, 1, 0, 1, 0],
    [1, 1, 0, 0, 0, 1, 0, 1],
    [0, 0, 1, 1, 1, 0, 1, 0],
    [0, 0, 1, 1, 0, 1, 0, 1],
], dtype=int)


def h(a: int, b: int) -> int:
    return 2 * (a % 2) + b % 2


def v(a: int, b: int) -> int:
    return 4 + 2 * (a % 2) + b % 2


def interactions() -> tuple[tuple[tuple[str, int, int], ...], ...]:
    """Return four layers of (basis, check row, data column) interactions."""
    layers: list[list[tuple[str, int, int]]] = [[] for _ in range(4)]
    for a, b in product(range(2), repeat=2):
        row = h(a, b)
        # Tomita-Svore X order: top, left, right, bottom (b, a, d, c).
        for layer, data in enumerate((v(a, b), h(a + 1, b), h(a, b), v(a, b + 1))):
            layers[layer].append(("X", row, data))
        # Improved Z order: top, right, left, bottom (b, d, a, c).
        for layer, data in enumerate((h(a, b + 1), v(a + 1, b), v(a, b), h(a, b))):
            layers[layer].append(("Z", row, data))
    return tuple(tuple(layer) for layer in layers)


class ToricBB8Schedule(SyndromeMeasurementStrategy):
    """Four-layer toric schedule for the exactly equivalent BB [[8,2,2]] matrices."""

    def get_circuit(
        self, code: BBCode, qubit_ids: QubitIDs | None = None
    ) -> tuple[stim.Circuit, MeasurementRecord]:
        validate_code(code)
        qubit_ids = QubitIDs.validated(qubit_ids or QubitIDs.from_code(code), code)
        circuit = stim.Circuit()
        circuit.append("R", qubit_ids.check)
        circuit.append("TICK")
        circuit.append("H", qubit_ids.checks_x)
        circuit.append("TICK")
        for layer in interactions():
            targets: list[int] = []
            for basis, row, data in layer:
                check = qubit_ids.check[row if basis == "X" else 4 + row]
                pair = (check, qubit_ids.data[data]) if basis == "X" else (qubit_ids.data[data], check)
                targets.extend(pair)
            circuit.append("CX", targets)
            circuit.append("TICK")
        circuit.append("H", qubit_ids.checks_x)
        circuit.append("TICK")
        circuit.append("M", qubit_ids.check)
        circuit.append("TICK")
        return circuit, MeasurementRecord({qubit: [i] for i, qubit in enumerate(qubit_ids.check)})


def validate_code(code: BBCode) -> None:
    observed = (code.num_qudits, code.dimension, int(code.get_distance_exact()))
    if observed != (8, 2, 2):
        raise ValueError(f"expected BB [[8,2,2]], observed {observed}")
    if not np.array_equal(code.matrix_x, EXPECTED_X):
        raise ValueError("BB8 X-check matrix does not match the registered toric relabeling")
    if not np.array_equal(code.matrix_z, EXPECTED_Z):
        raise ValueError("BB8 Z-check matrix does not match the registered toric relabeling")


def gf2_rank(matrix: np.ndarray) -> int:
    """Return matrix rank over GF(2), without relying on qLDPC internals."""
    reduced = np.array(matrix, dtype=np.uint8, copy=True) % 2
    rank = 0
    for column in range(reduced.shape[1]):
        pivots = np.flatnonzero(reduced[rank:, column])
        if not len(pivots):
            continue
        pivot = rank + int(pivots[0])
        reduced[[rank, pivot]] = reduced[[pivot, rank]]
        for row in range(reduced.shape[0]):
            if row != rank and reduced[row, column]:
                reduced[row] ^= reduced[rank]
        rank += 1
        if rank == reduced.shape[0]:
            break
    return rank


def toric_matrices() -> tuple[np.ndarray, np.ndarray]:
    """Construct the 2x2 toric-code checks directly from vertices and plaquettes."""
    matrix_x = np.zeros((4, 8), dtype=np.uint8)
    matrix_z = np.zeros((4, 8), dtype=np.uint8)
    for a, b in product(range(2), repeat=2):
        row = h(a, b)
        matrix_x[row, [h(a, b), h(a + 1, b), v(a, b), v(a, b + 1)]] = 1
        matrix_z[row, [h(a, b), h(a, b + 1), v(a, b), v(a + 1, b)]] = 1
    return matrix_x, matrix_z


def certify_toric_code(code: BBCode) -> dict[str, object]:
    """Independently certify the toric matrices, logical quotient, and exact distance."""
    toric_x, toric_z = toric_matrices()
    if not np.array_equal(toric_x, code.matrix_x) or not np.array_equal(toric_z, code.matrix_z):
        raise ValueError("independently constructed toric checks do not match the BB matrices")
    if np.any(toric_x @ toric_z.T % 2):
        raise ValueError("independently constructed toric checks do not commute")

    stabilizers = np.block([
        [toric_x, np.zeros_like(toric_x)],
        [np.zeros_like(toric_z), toric_z],
    ])
    logicals = np.asarray(code.get_logical_ops(), dtype=np.uint8)
    if logicals.shape != (4, 16):
        raise ValueError(f"expected four length-16 logical operators, observed {logicals.shape}")
    symplectic = (logicals[:, :8] @ logicals[:, 8:].T + logicals[:, 8:] @ logicals[:, :8].T) % 2
    stabilizer_rank = gf2_rank(stabilizers)
    if stabilizer_rank != 6 or gf2_rank(np.vstack((stabilizers, logicals))) != 10:
        raise ValueError("logical operators do not span the four-dimensional normalizer quotient")
    if gf2_rank(symplectic) != 4:
        raise ValueError("logical operators do not form a nondegenerate symplectic basis")

    stabilizer_x: set[tuple[int, ...]] = set()
    stabilizer_z: set[tuple[int, ...]] = set()
    for count in range(1 << 4):
        x_vector = np.zeros(8, dtype=np.uint8)
        z_vector = np.zeros(8, dtype=np.uint8)
        for bit in range(4):
            if count >> bit & 1:
                x_vector ^= toric_x[bit]
                z_vector ^= toric_z[bit]
        stabilizer_x.add(tuple(map(int, x_vector)))
        stabilizer_z.add(tuple(map(int, z_vector)))
    minimum_weight = 9
    minimum_count = 0
    for x_mask in range(1 << 8):
        x_vector = np.array([(x_mask >> bit) & 1 for bit in range(8)], dtype=np.uint8)
        if np.any(toric_z @ x_vector % 2):
            continue
        for z_mask in range(1 << 8):
            z_vector = np.array([(z_mask >> bit) & 1 for bit in range(8)], dtype=np.uint8)
            if np.any(toric_x @ z_vector % 2):
                continue
            if tuple(x_vector) in stabilizer_x and tuple(z_vector) in stabilizer_z:
                continue
            weight = int(np.count_nonzero(x_vector | z_vector))
            if weight < minimum_weight:
                minimum_weight, minimum_count = weight, 1
            elif weight == minimum_weight:
                minimum_count += 1
    if minimum_weight != 2:
        raise ValueError(f"independent exhaustive search found code distance {minimum_weight}")
    return {
        "construction": "2x2 periodic square-lattice stars and plaquettes",
        "matrix_match": True,
        "css_orthogonality": True,
        "stabilizer_rank": stabilizer_rank,
        "encoded_qubits": 8 - stabilizer_rank,
        "logical_quotient_rank": gf2_rank(np.vstack((stabilizers, logicals))) - stabilizer_rank,
        "logical_symplectic_rank": gf2_rank(symplectic),
        "logical_symplectic_matrix": symplectic.tolist(),
        "exact_pauli_distance": minimum_weight,
        "minimum_weight_logical_pauli_count": minimum_count,
    }


def validate_layers(code: BBCode) -> dict[str, object]:
    expected = {
        (basis, row, data)
        for basis, matrix in (("X", code.matrix_x), ("Z", code.matrix_z))
        for row, column in zip(*np.where(matrix))
        for data in [int(column)]
    }
    observed = {item for layer in interactions() for item in layer}
    if len(observed) != 32 or observed != expected:
        raise ValueError("schedule does not cover every Tanner interaction exactly once")
    for number, layer in enumerate(interactions(), start=1):
        used: set[tuple[str, int] | tuple[str, str, int]] = set()
        for basis, row, data in layer:
            endpoints = {("data", data), ("check", basis, row)}
            if used & endpoints:
                raise ValueError(f"interaction layer {number} is not a matching")
            used |= endpoints
        if len(layer) != 8 or len(used) != 16:
            raise ValueError(f"interaction layer {number} does not contain eight disjoint pairs")
    return {"interaction_count": 32, "layer_count": 4, "pairs_per_layer": [8] * 4}


def validate_syndromes(code: BBCode, strategy: ToricBB8Schedule) -> dict[str, int]:
    extraction, record = strategy.get_circuit(code)
    checked = 0
    for data in range(8):
        for error in "XYZ":
            circuit = get_encoding_circuit(code)
            circuit.append(f"{error}_ERROR", [data], [1])
            circuit += extraction
            for check in range(8, 16):
                circuit.append("DETECTOR", record.get_target_rec(check))
            observed = circuit.compile_detector_sampler().sample(1).ravel().astype(int)
            expected_x = EXPECTED_X[:, data] if error in "YZ" else np.zeros(4, dtype=int)
            expected_z = EXPECTED_Z[:, data] if error in "XY" else np.zeros(4, dtype=int)
            if not np.array_equal(observed, np.concatenate((expected_x, expected_z))):
                raise ValueError(f"wrong syndrome for {error} error on data qubit {data}")
            checked += 1
    return {"single_data_pauli_cases": checked}


NOISE_INSTRUCTIONS = {
    "DEPOLARIZE1", "DEPOLARIZE2", "X_ERROR", "Y_ERROR", "Z_ERROR",
    "PAULI_CHANNEL_1", "PAULI_CHANNEL_2",
}
MEASUREMENTS = {"M", "MX", "MY"}


def si1000_mechanisms(circuit: stim.Circuit) -> Iterator[dict[str, object]]:
    """Enumerate every Pauli branch at every location emitted by SI1000."""
    last_operation = ""
    one_qubit_targets: set[int] = set()
    tick = 0
    for index, instruction in enumerate(circuit.flattened()):
        name = instruction.name
        targets = [target.qubit_value for target in instruction.targets_copy() if target.is_qubit_target]
        args = instruction.gate_args_copy()
        if name == "TICK":
            tick += 1
            last_operation, one_qubit_targets = "", set()
            continue
        if name in MEASUREMENTS and args:
            flip = {"M": "X", "MX": "Z", "MY": "X"}[name]
            for offset, qubit in enumerate(targets):
                yield {
                    "instruction_index": index, "target_offset": offset, "tick": tick,
                    "category": "readout", "source_instruction": name,
                    "pauli": flip, "qubits": [qubit], "branch_probability": args[0],
                }
        elif name in {"X_ERROR", "Y_ERROR", "Z_ERROR"}:
            category = "reset" if last_operation in {"R", "RX", "RY"} else "other_pauli_channel"
            for offset, qubit in enumerate(targets):
                yield {
                    "instruction_index": index, "target_offset": offset, "tick": tick,
                    "category": category, "source_instruction": name,
                    "pauli": name[0], "qubits": [qubit], "branch_probability": args[0],
                }
        elif name == "DEPOLARIZE1":
            if args[0] == 2 * NOISE_P:
                categories = ["waiting_for_measurement_or_reset"] * len(targets)
            else:
                categories = [
                    "one_qubit_clifford" if last_operation == "one_qubit_clifford" and qubit in one_qubit_targets else "idle"
                    for qubit in targets
                ]
            for offset, (qubit, category) in enumerate(zip(targets, categories, strict=True)):
                for pauli in "XYZ":
                    yield {
                        "instruction_index": index, "target_offset": offset, "tick": tick,
                        "category": category, "source_instruction": name,
                        "pauli": pauli, "qubits": [qubit], "branch_probability": args[0] / 3,
                    }
        elif name == "DEPOLARIZE2":
            for offset in range(0, len(targets), 2):
                qubits = targets[offset:offset + 2]
                for p1, p2 in product("IXYZ", repeat=2):
                    if p1 == p2 == "I":
                        continue
                    yield {
                        "instruction_index": index, "target_offset": offset // 2, "tick": tick,
                        "category": "two_qubit_clifford", "source_instruction": name,
                        "pauli": p1 + p2, "qubits": qubits, "branch_probability": args[0] / 15,
                    }
        elif name in {"PAULI_CHANNEL_1", "PAULI_CHANNEL_2"}:
            raise ValueError(f"unsupported SI1000 channel emitted at instruction {index}: {name}")
        if name in {"H", "S", "S_DAG", "SQRT_X", "SQRT_X_DAG"}:
            last_operation, one_qubit_targets = "one_qubit_clifford", set(targets)
        elif name not in NOISE_INSTRUCTIONS and name not in {"DETECTOR", "OBSERVABLE_INCLUDE", "SHIFT_COORDS", "QUBIT_COORDS"}:
            last_operation, one_qubit_targets = name, set()


def circuit_with_single_mechanism(circuit: stim.Circuit, mechanism: dict[str, object]) -> stim.Circuit:
    """Strip stochastic noise and insert one selected SI1000 Pauli branch deterministically."""
    faulty = stim.Circuit()
    target_index = int(mechanism["instruction_index"])
    for index, instruction in enumerate(circuit.flattened()):
        name = instruction.name
        if index == target_index and name in MEASUREMENTS:
            for pauli, qubit in zip(str(mechanism["pauli"]), mechanism["qubits"], strict=True):
                if pauli != "I":
                    faulty.append(f"{pauli}_ERROR", [int(qubit)], [1])
        if name in NOISE_INSTRUCTIONS:
            if index == target_index:
                for pauli, qubit in zip(str(mechanism["pauli"]), mechanism["qubits"], strict=True):
                    if pauli != "I":
                        faulty.append(f"{pauli}_ERROR", [int(qubit)], [1])
            continue
        if name in MEASUREMENTS and instruction.gate_args_copy():
            faulty.append(name, instruction.targets_copy())
        else:
            faulty.append(instruction)
    return faulty


def analyze_si1000_mechanisms(circuit: stim.Circuit) -> tuple[dict[str, object], list[dict[str, object]]]:
    rows: list[dict[str, object]] = []
    category_counts: dict[str, int] = {}
    failures: list[str] = []
    for number, mechanism in enumerate(si1000_mechanisms(circuit), start=1):
        detectors, observables = circuit_with_single_mechanism(circuit, mechanism).compile_detector_sampler().sample(
            1, separate_observables=True
        )
        category = str(mechanism["category"])
        category_counts[category] = category_counts.get(category, 0) + 1
        row = {
            "mechanism_id": f"si1000-{number:05d}",
            **mechanism,
            "detector_ids": np.flatnonzero(detectors.ravel()).tolist(),
            "logical_observable_ids": np.flatnonzero(observables.ravel()).tolist(),
        }
        if row["logical_observable_ids"] and not row["detector_ids"]:
            failures.append(str(row["mechanism_id"]))
        rows.append(row)
    required = {
        "reset", "readout", "one_qubit_clifford", "two_qubit_clifford", "idle",
        "waiting_for_measurement_or_reset",
    }
    if missing := required - category_counts.keys():
        raise ValueError(f"SI1000 mechanism audit omitted categories: {sorted(missing)}")
    expected_counts = {
        "reset": 32,
        "readout": 32,
        "one_qubit_clifford": 72,
        "two_qubit_clifford": 1440,
        "idle": 528,
        "waiting_for_measurement_or_reset": 168,
    }
    if category_counts != expected_counts:
        raise ValueError(f"SI1000 mechanism counts changed: {category_counts}")
    summary = {
        "scope": "Every Pauli branch at every stochastic location emitted by qldpc SI1000NoiseModel for this circuit",
        "mechanism_count": len(rows),
        "category_counts": category_counts,
        "undetected_logical_mechanism_ids": failures,
    }
    return summary, rows


def has_undetected_logical_mechanism(dem: stim.DetectorErrorModel) -> bool:
    for instruction in dem.flattened():
        if instruction.type != "error":
            continue
        targets = instruction.targets_copy()
        has_detector = any(target.is_relative_detector_id() for target in targets)
        has_logical = any(target.is_logical_observable_id() for target in targets)
        if has_logical and not has_detector:
            return True
    return False


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def effective_decoder_settings(
    dem: stim.DetectorErrorModel, constructor_kwargs: dict[str, object]
) -> dict[str, object]:
    compiled = SinterDecoder(
        simplify=True, decompose_errors=False, **constructor_kwargs
    ).compile_decoder_for_dem(dem).decoder
    names = [
        "max_iter", "bp_method", "ms_scaling_factor", "schedule", "omp_thread_count",
        "random_serial_schedule", "random_schedule_seed", "serial_schedule_order",
        "osd_method", "osd_order", "lsd_method", "lsd_order", "input_vector_type",
    ]
    settings: dict[str, object] = {}
    for name in names:
        if not hasattr(compiled, name):
            continue
        value = getattr(compiled, name)
        settings[name] = value.tolist() if isinstance(value, np.ndarray) else value
    if settings["max_iter"] != 80 or settings["bp_method"] != "product_sum":
        raise ValueError("compiled decoder settings differ from the frozen contract")
    return settings


def build(run_dir: Path) -> None:
    out = run_dir / "qualification"
    if out.exists():
        raise SystemExit(f"refusing to overwrite immutable artifact directory: {out}")
    out.mkdir(parents=True)
    code = BBCode({x: 2, y: 2}, 1 + x, 1 + y)
    strategy = ToricBB8Schedule()
    validate_code(code)
    toric_certificate = certify_toric_code(code)
    layer_results = validate_layers(code)
    syndrome_results = validate_syndromes(code, strategy)

    circuits: dict[str, stim.Circuit] = {}
    for basis_name, basis in (("x", Pauli.X), ("z", Pauli.Z)):
        circuits[basis_name] = get_memory_experiment(
            code,
            basis=basis,
            num_rounds=ROUNDS,
            noise_model=SI1000NoiseModel(NOISE_P),
            syndrome_measurement_strategy=strategy,
        )
    control = get_memory_experiment(
        code,
        basis=Pauli.X,
        num_rounds=ROUNDS,
        noise_model=DepolarizingNoiseModel(NOISE_P),
        syndrome_measurement_strategy=strategy,
    )
    dems = {basis: circuit.detector_error_model(decompose_errors=False) for basis, circuit in circuits.items()}
    control_dem = control.detector_error_model(decompose_errors=False)

    distances: dict[str, int] = {}
    fault_results: dict[str, object] = {}
    fault_rows: dict[str, list[dict[str, object]]] = {}
    for basis, circuit in circuits.items():
        distances[basis] = len(circuit.shortest_graphlike_error(canonicalize_circuit_errors=True))
        fault_results[basis], fault_rows[basis] = analyze_si1000_mechanisms(circuit)
        if fault_results[basis]["undetected_logical_mechanism_ids"]:  # type: ignore[index]
            raise ValueError(f"{basis}-basis circuit has an undetected single-fault logical mechanism")
        if distances[basis] != 2 or has_undetected_logical_mechanism(dems[basis]):
            raise ValueError(f"{basis}-basis noisy circuit does not preserve graphlike distance two")

    (out / "primary_circuit.stim").write_text(str(circuits["x"]), encoding="utf-8")
    (out / "primary_dem.stim").write_text(str(dems["x"]), encoding="utf-8")
    (out / "z_basis_circuit.stim").write_text(str(circuits["z"]), encoding="utf-8")
    (out / "z_basis_dem.stim").write_text(str(dems["z"]), encoding="utf-8")
    (out / "control_circuit.stim").write_text(str(control), encoding="utf-8")
    (out / "control_dem.stim").write_text(str(control_dem), encoding="utf-8")
    for basis, rows in fault_rows.items():
        (out / f"fault-mechanisms-{basis}.jsonl").write_text(
            "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8"
        )
    (out / "code.json").write_text(json.dumps({
        "family": "reduced BB/generalized-bicycle",
        "construction": "orders (2,2), A=1+x, B=1+y",
        "parameters": [8, 2, 2],
        "toric_data_mapping": {f"q{i}": label for i, label in enumerate(
            ("h00", "h01", "h10", "h11", "v00", "v01", "v10", "v11")
        )},
        "matrix_x": EXPECTED_X.tolist(),
        "matrix_z": EXPECTED_Z.tolist(),
        "logical_operators": [[int(value) for value in row] for row in code.get_logical_ops()],
    }, indent=2) + "\n", encoding="utf-8")
    (out / "schedule.json").write_text(json.dumps({
        "name": "Tomita-Svore weight-4 order transferred by exact toric relabeling",
        "rounds": ROUNDS,
        "source": {
            "citation": "Y. Tomita and K. M. Svore, Phys. Rev. A 90, 062320 (2014)",
            "doi": "10.1103/PhysRevA.90.062320",
            "official_url": "https://link.aps.org/doi/10.1103/PhysRevA.90.062320",
            "accessible_text": "https://arxiv.org/html/1404.3747v3#S3.SS2",
        },
        "x_order": ["top", "left", "right", "bottom"],
        "z_order": ["top", "right", "left", "bottom"],
        "layers": [
            [{"basis": basis, "check_row": row, "data_q": data} for basis, row, data in layer]
            for layer in interactions()
        ],
        "cnot_orientation": {"X": "check_to_data", "Z": "data_to_check"},
        "qldpc_api_source": "qldpc 0.3.3 qldpc/circuits/memory/syndrome_measurement.py and bookkeeping.py",
        "transfer_scope": "The paper publishes a surface-code order; BB8 use is this run's exact matrix-equivalence transfer.",
    }, indent=2) + "\n", encoding="utf-8")
    (out / "fault-analysis.json").write_text(json.dumps(fault_results, indent=2) + "\n", encoding="utf-8")
    (out / "toric-certificate.json").write_text(
        json.dumps(toric_certificate, indent=2) + "\n", encoding="utf-8"
    )
    (out / "validation.json").write_text(json.dumps({
        "code_parameters": [8, 2, 2],
        "toric_certificate": toric_certificate,
        "layers": layer_results,
        "syndromes": syndrome_results,
        "shortest_graphlike_error_length": distances,
        "dem_has_undetected_logical_mechanism": {
            basis: has_undetected_logical_mechanism(dem) for basis, dem in dems.items()
        },
    }, indent=2) + "\n", encoding="utf-8")
    (out / "decoders.json").write_text(json.dumps({
        "sinter_settings": {"simplify": True, "decompose_errors": False},
        "primary": {
            "name": "BP+OSD",
            "constructor_kwargs": PRIMARY_DECODER_KWARGS,
            "effective_settings": effective_decoder_settings(dems["x"], PRIMARY_DECODER_KWARGS),
        },
        "secondary": {
            "name": "BP+LSD",
            "constructor_kwargs": SECONDARY_DECODER_KWARGS,
            "effective_settings": effective_decoder_settings(dems["x"], SECONDARY_DECODER_KWARGS),
        },
        "source": {
            "qldpc": "qldpc 0.3.3 qldpc/decoders/sinter.py and retrieval.py",
            "ldpc": "ldpc 2.4.1",
        },
    }, indent=2) + "\n", encoding="utf-8")
    (out / "schedule-timing.json").write_text(json.dumps({
        "status": "FROZEN_SIMULATION_TIMING_NOT_BB8_MEASUREMENT",
        "architecture_setting": "Tomita-Svore SC_H (Helmer superconducting setting)",
        "source": {
            "citation": "Y. Tomita and K. M. Svore, Phys. Rev. A 90, 062320 (2014), Table III",
            "doi": "10.1103/PhysRevA.90.062320",
            "local_file": "papers/22_Tomita_Svore_2014_Low_Distance_Surface_Codes.pdf",
            "local_sha256": "2984c967ac977db57d1c5793d0ab5385cdd5dc18d9b20bcb3b99453ed7fa21b7",
            "evidence_class": "A: reported simulation parameters, not a BB8 measurement",
        },
        "layers": [
            {"operation": "syndrome_reset", "count": 1, "duration_ns": 40},
            {"operation": "x_check_hadamard", "count": 1, "duration_ns": 5},
            {"operation": "cnot", "count": 4, "duration_ns_each": 20},
            {"operation": "x_check_hadamard", "count": 1, "duration_ns": 5},
            {"operation": "syndrome_measurement", "count": 1, "duration_ns": 35},
        ],
        "concurrency": "Eight disjoint operations execute concurrently in each CNOT layer",
        "syndrome_round_duration_ns": 165,
        "memory_experiment": {
            "syndrome_rounds": 3,
            "final_data_measurement_ns": 35,
            "total_duration_ns": 530,
        },
        "noise_relation": "SI1000 probabilities are fixed independently of these durations; timing is reserved for later schedule-aware physical mapping.",
    }, indent=2) + "\n", encoding="utf-8")
    (out / "hardware-stack.json").write_text(json.dumps({
        "status": "FROZEN_PHASE0_SIMULATION_CONTRACT_NOT_PHYSICAL_VALIDATION",
        "layout_architecture": {
            "source": "Mathews et al., HAL, papers/02_Mathews_2026_HAL_qLDPC_Placement_Routing.pdf",
            "source_sha256": "c6e032bd3982ae95de10709ff24b241dca2742fb2a108b482cc235bffe1c936a",
            "qubit_tiers": 1,
            "maximum_routing_tiers": 5,
            "maximum_total_tiers": 6,
            "tier_definition": "abstract pair of opposing signal layers in a flip-chip interface",
            "tier_coordinates": "discrete labels; no physical z conversion",
            "vertical_transitions": "abstract HAL face/tier switches; bump and TSV dimensions are not assigned",
        },
        "local_physical_reference": {
            "source": "Song et al., arXiv:2606.02440v1, Appendices A2 and B",
            "source_sha256": "355b1e08dd7531c66c834a1b01b40c1f01340b538fc6855f45150f7247808224",
            "evidence_scope": "same-layer parallel CPW reference only; not a HAL coupler realization",
            "substrate": {"material": "high-resistivity silicon", "thickness_um": 520, "relative_permittivity": 11.45},
            "metal": {"material": "niobium", "thickness_nm": 120},
            "cpw": {"trace_width_um": 10, "gap_width_um": 5.5, "published_parallel_overlap_mm": 5},
            "minimum_spacing_or_coupler_bounds": None,
            "backside_package_and_transition_geometry": None,
        },
        "separation_rule": "HAL coordinates, tier labels, lengths, and transitions are not converted into Song dimensions.",
        "phase_limits": {
            "phase0": "QEC circuit and SI1000 qualification only",
            "phase1": "abstract connectivity-preserving placement/routing only",
            "phase2": "blocked until physical scale, route selection, coupler meaning, transitions, and missing boundaries are preregistered",
        },
    }, indent=2) + "\n", encoding="utf-8")
    (out / "noise.json").write_text(json.dumps({
        "primary": {"name": "SI1000NoiseModel", "p": NOISE_P},
        "control": {"name": "DepolarizingNoiseModel", "p": NOISE_P, "role": "descriptive"},
        "layout_induced_faults": "excluded",
    }, indent=2) + "\n", encoding="utf-8")
    files = sorted(path for path in out.iterdir() if path.is_file())
    manifest = {"python": platform.python_version(), "artifacts": {path.name: digest(path) for path in files}}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir", type=Path)
    build(parser.parse_args().run_dir)
