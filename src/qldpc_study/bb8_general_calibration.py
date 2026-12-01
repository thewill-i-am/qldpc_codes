"""Campaign IV BB8 input contract, finite protocol and immutable receipts."""

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

from .bb8_cz_workflow import CAMPAIGN, NOMINAL, PRE, Sources, _archive_intake, _external_intake
from .geometry_risk_pipeline import checkpoint, immutable_json, load, read_checkpoint, require, signature


FAMILY = 'BB8_IV_MATRIX_BOUND_SHARED_NATIVE_V2'
PRODUCER_SOURCES = ('scripts/run_bb8_general_calibration.py',
                    'src/qldpc_study/bb8_general_calibration.py',
                    'src/qldpc_study/bb8_general_calibration_engine.py')
FRAME_KEY = 'shared_native_frame_GHz'
EMBEDDING_POLICY = 'SAME_FULL_ARM_IDLE_DRESSED_INPUT_AND_READOUT_PER_NUMERICAL_ROLE'
SEAL = '0877fc572f4dc1c79b9c2f4f9c410ef03f9584d3af054666584d1763a2a6b8b0'
PAIRS = ((0, 1), (2, 3))
TERMINALS = ('X0', 'D4', 'X1', 'D5')
MW_NAMES = ('D4_Ry90', 'D4_Rx180', 'D5_Ry90', 'D5_Rx180')
CUTOFF = 22
AS_BYTES = 4 * 1024**3
THREADS = ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
           'BLIS_NUM_THREADS', 'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS')
GATES = dict(overlap=.99, leakage=.001, isometry=1e-9, basis_return=.995,
             min_diagonal=.5, phase_rad=.1, movement=.0002)


def encode(doc):
    return json.dumps(doc, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


@dataclass(frozen=True)
class MatrixHandoff:
    """Immutable matrix and metadata payload. Consumers get fresh decoded copies."""

    canonical_bytes: bytes

    @property
    def sha256(self):
        return sha256(self.canonical_bytes).hexdigest()

    def document(self):
        return json.loads(self.canonical_bytes)


def intake(root, *, archive=None, matrix=None, matrix_sha256=None):
    """Reuse sealed geometry and archive verification; do not import selected controls."""
    require((archive is not None) != (matrix is not None), 'Choose exactly one archive or pinned EM handoff')
    require(archive in (None, 'h2_p3', 'h12_p3') and (matrix is not None) == (matrix_sha256 is not None),
            'Unknown archive or missing/unexpected matrix SHA-256')
    src = Sources(root)
    predecessor, _ = src.document(CAMPAIGN / 'EXPORT_MANIFEST.json', SEAL)
    pre = src.seal(PRE)
    follow_name = (PRE / 'em_sensitivity/h12_full_h_followup/registration.json').as_posix()
    follow, follow_ref = src.document(follow_name, pre[follow_name])
    anchor, _ = src.document(NOMINAL, pre[NOMINAL])
    em = (_archive_intake(src, pre, anchor, follow, archive) if archive else
          _external_intake(src, pre, matrix, matrix_sha256))
    require(tuple(em['terminal_order']) == TERMINALS and tuple(follow['terminal_order']) == TERMINALS,
            'Terminal order differs from the retained BB8 motif')
    for module in ('bb8_cz_workflow', 'bb8_cz_composition', 'bb8_cz_search'):
        name = f'src/qldpc_study/{module}.py'
        src.file(name, predecessor['files'][name])
    for module in ('hamiltonian', 'dynamics', 'pulse_calibration', 'fused_charge_propagation',
                   'stationary_propagation', 'validated_propagation'):
        name = f'src/qldpc_study/{module}.py'
        src.file(name, follow['hashes'][name])
    prior = src.seal(PRE.parent / 'BB8_2026-11-24_leakage-transport')
    cal_reg = PRE.parent / 'BB8_2026-11-24_leakage-transport/calibration/registration.json'
    cal_doc, _ = src.document(cal_reg, prior[cal_reg.as_posix()])
    name = 'src/qldpc_study/bb8_recalibration.py'
    src.file(name, cal_doc['source_hashes'][name])
    for name in ('src/qldpc_study/geometry_risk_pipeline.py', *PRODUCER_SOURCES):
        src.file(name, pre.get(name))
    return MatrixHandoff(encode(dict(
        kind='bb8-iv-matrix-control-handoff-v2', family=FAMILY, em=em, EJ_GHz=follow['EJ_GHz'],
        CJ_F=follow['CJ_F'], idle_flux_Phi0=follow['idle_flux_Phi0'], terminal_order=follow['terminal_order'],
        target=follow['target'], cutoff=CUTOFF, embedding_policy=EMBEDDING_POLICY, template_source=follow_ref,
        template=follow['controls'], sources=src.hashes)))


@dataclass(frozen=True)
class Numerics:
    levels: int
    dt_ns: float


@dataclass(frozen=True)
class CZRecipe:
    detuning_delta_MHz: float
    ramp_ns: float
    shape: str


@dataclass(frozen=True)
class MotifChoice:
    """A finite chronological optimizer coordinate, in ns relative to template idle."""

    slot_idle_delta_ns: float


@dataclass(frozen=True)
class Protocol:
    primary: Numerics
    fine_dt_ns: float
    fine_levels: int
    carrier_offsets_MHz: tuple[float, ...]
    cz: tuple[CZRecipe, ...]
    hold_ns_first_last_step: tuple[int, int, int]
    motif: tuple[MotifChoice, ...]
    diagnostic: bool

    def holdouts(self):
        return (('time', Numerics(self.primary.levels, self.fine_dt_ns)),
                ('basis', Numerics(self.fine_levels, self.primary.dt_ns)),
                ('joint', Numerics(self.fine_levels, self.fine_dt_ns)))


PROTOCOLS = {
    'bounded': Protocol(Numerics(5, .05), .025, 7, (0., -1., 1.),
                        (CZRecipe(4., 24., 'sin2'), CZRecipe(12., 30., 'quintic'),
                         CZRecipe(20., 40., 'sin2'), CZRecipe(0., 50., 'quintic')),
                        (100, 1000, 1), (MotifChoice(0.), MotifChoice(-5.), MotifChoice(5.)), False),
}
PROOF_PROFILE = 'shared-native-proof'
PROOF_NUMERICS = Numerics(4, .125)


class IncompleteAttempt(RuntimeError):
    pass


class Ledger:
    """A physical job is keyed independent of role and can be claimed only once."""

    def __init__(self, run_dir, binding, *, read_only=False):
        self.run_dir = Path(run_dir)
        self.binding = binding
        self.read_only = read_only

    def evaluate(self, physical, run):
        definition = dict(binding=self.binding, physical=physical)
        key = signature(definition)
        directory = self.run_dir / 'jobs' / key
        claim = directory / 'claim.json'
        if claim.exists():
            require(load(claim) == definition, 'Physical job claim mismatch')
            found = read_checkpoint(directory, definition)
            if found is not None:
                return dict(job=key, **found)
            raise IncompleteAttempt(f'Claimed physical job has no completed receipt: {key}')
        if self.read_only:
            raise IncompleteAttempt(f'No completed work for physical job: {key}')
        directory.mkdir(parents=True, exist_ok=False)
        immutable_json(claim, definition)
        result = run()
        checkpoint(directory, definition, result)
        return dict(job=key, **result)

    def event(self, name, payload):
        path = self.run_dir / (name + '.json')
        if self.read_only:
            require(load(path) == payload, f'Event receipt mismatch: {name}')
        else:
            immutable_json(path, payload)


def risk_admission(outcome=None):
    """No authenticated endpoint channel/admission adapter exists in this workflow."""
    status = outcome.get('validation', {}).get('status') if isinstance(outcome, dict) else None
    blockers = ['AUTHENTICATED_ENDPOINT_CHANNEL_AND_RISK_AUTHORITY_UNAVAILABLE']
    if status != 'FROZEN_FULL_AND_COUNTERFACTUAL_NUMERICS_PASS':
        blockers.insert(0, 'NO_QUALIFIED_FROZEN_CHRONOLOGICAL_PACKET')
    return dict(status='BLOCKED', risk_admitted=False, spatial_admission=False, blockers=blockers)
