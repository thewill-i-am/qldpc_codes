"""Strict BB8 geometry, immutable stage storage and point decision rules."""

from contextlib import contextmanager
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile

import numpy as np

TERMINALS = ('X0', 'D4', 'X1', 'D5')
SPACINGS = (80, 100, 120, 160)
ARMS = ('full', 'no_parasitic')
ROLES = {'reference': (9, .00625), 'time': (9, .0125), 'basis': (11, .0125)}
CONTEXTS = tuple((b, bridge, p) for b in ('x', 'z') for bridge in ('dark', 'randomize') for p in (0., .5, 1.))
DECODERS = ('BP_OSD', 'BP_LSD')
RATE_ARMS = ('ideal', 'full', 'independent_full', 'no_parasitic', 'independent_no_parasitic')
GUARD = 1e-9
EXACT = 1e-10
NOMINAL = 'data/em/bb8_glass_h2_p3_final.json'


def required_em_comparisons(spacing):
    labels = ['h4_p3', 'h2_p2']
    if spacing == 100:
        labels.append('tight_linear')
    if spacing in (80, 160):
        labels += ['lateral_padding', 'below_substrate_padding', 'above_top_ground_padding']
    return tuple(labels)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(x):
    try:
        return type(x) in (float, int) and math.isfinite(x)
    except OverflowError:
        return False


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def checked(path, expected):
    require(isinstance(expected, str) and re.fullmatch('[0-9a-f]{64}', expected), f'Missing or malformed SHA256: {path}')
    require(sha(path) == expected, f'SHA256 mismatch: {path}')
    return Path(path)


def object_entries(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f'Duplicate JSON key: {key}')
        result[key] = value
    return result


def _float(text):
    value = float(text)
    require(math.isfinite(value), f'Nonfinite JSON number: {text}')
    return value


def load(path):
    return json.loads(Path(path).read_text(), object_pairs_hook=object_entries, parse_constant=_float, parse_float=_float)


def _json(data):
    return json.dumps(data, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def signature(data):
    return hashlib.sha256(_json(data)).hexdigest()


def within(root, name):
    path = (root / name).resolve()
    require(path.is_relative_to(root.resolve()), f'Path escapes {root}: {name}')
    return path


def validate_matrix(data, *, historical_nominal=False):
    """Canonical signed Maxwell artifact, in SI. Never round, repair or mask C."""
    require(isinstance(data, dict), 'Matrix artifact must be a JSON object')
    spacing = 100 if historical_nominal and 'spacing_um' not in data else data.get('spacing_um')
    require(number(spacing) and spacing in SPACINGS, 'spacing_um must be on the registered finite grid')
    require(data.get('terminal_order') == list(TERMINALS), 'Incorrect terminal_order; do not reorder automatically')
    units = data.get('units')
    require(isinstance(units, dict) and units.get('C_F') == 'F' and units.get('C_inverse_per_F') == '1/F'
            and units.get('spacing_um', 'um') == 'um', 'Expected F, 1/F and um for C, inverse and spacing')

    def array(field):
        rows = data.get(field)
        require(isinstance(rows, list) and len(rows) == 4 and all(isinstance(r, list) and len(r) == 4
                and all(number(x) for x in r) for r in rows), f'{field} must be a finite numeric 4x4 array')
        return np.asarray(rows, float)

    C, supplied = array('C_F'), array('C_inverse_per_F')
    require(np.allclose(C, C.T, rtol=1e-12, atol=0), 'C_F is not symmetric')
    require(np.all(C[np.triu_indices(4, 1)] < 0) and np.all(C.sum(1) > 0), 'Not a grounded, signed Maxwell matrix')
    require(np.linalg.eigvalsh(C).min() > 0, 'C_F is not positive definite')
    inverse = np.linalg.inv(C)
    residual = float(np.linalg.norm(C @ supplied - np.eye(4), 2))
    require(np.isfinite(inverse).all() and residual < 1e-10
            and np.allclose(supplied, inverse, rtol=1e-9, atol=0), 'C_inverse_per_F disagrees with the complete C_F')
    for field, value in data.items():
        if field.endswith('_sha256'):
            require(isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value), f'Invalid {field}')
    if 'near_edge_mesh_length_um' in data:
        require(number(data['near_edge_mesh_length_um']) and data['near_edge_mesh_length_um'] > 0, 'Invalid mesh length')
    if 'field_order' in data:
        require(type(data['field_order']) is int and data['field_order'] > 0, 'Invalid field order')
    return dict(spacing_um=int(spacing), C=C, inverse=inverse, inverse_residual=residual,
                condition_number=float(np.linalg.cond(C)))


def atomic_new(path, data):
    """Publish an immutable file atomically; a killed writer cannot expose partial bytes."""
    path = Path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.pending-', delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            os.link(temp, path)
            d = os.open(path.parent, os.O_DIRECTORY)
            try:
                os.fsync(d)
            finally:
                os.close(d)
        finally:
            temp.unlink(missing_ok=True)


def immutable_json(path, row):
    path = Path(path)
    content = _json(row) + b'\n'
    try:
        atomic_new(path, content)
    except FileExistsError:
        require(path.read_bytes() == content, f'Immutable checkpoint differs: {path}')


@contextmanager
def exclusive(directory):
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / '.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def read_checkpoint(directory, definition):
    """Single-file commit marker: the payload and artifact digests are verified on reuse."""
    path = directory / 'checkpoint.json'
    if not path.exists():
        return None
    row = load(path)
    require(row['definition'] == definition and signature(row['payload']) == row['payload_sha256'], f'Invalid checkpoint: {path}')
    for name, digest in row['artifacts'].items():
        checked(within(directory, name), digest)
    return row['payload']


def checkpoint(directory, definition, payload, artifacts=()):
    checks = {str(Path(path).relative_to(directory)): sha(path) for path in artifacts}
    immutable_json(directory / 'checkpoint.json', dict(definition=definition, payload=payload,
                   payload_sha256=signature(payload), artifacts=checks))


def gate_screen(metrics):
    checks = dict(overlap=metrics['average_target_overlap'] >= .99,
                  average_leakage=metrics['average_final_leakage'] <= .001,
                  worst_leakage=metrics['worst_final_leakage'] <= .001)
    return dict(checks=checks, passed=all(checks.values()), metrics=metrics)


def point_decision(reference, time, basis, em=(), *, gate_pass, interface_pass, required_em=(), em_provenance_pass=False):
    """Context/decoder margins. Inputs are observed rates, never guessed error bars.

    `em` maps each registered comparison label to that same geometry's full rate
    grid, with numerical qualification performed upstream for the comparison.
    """
    def index(rows):
        entries = {}
        for r in rows:
            k = (r['basis'], r['bridge'], r['leaked_one'], r['decoder'])
            require(k not in entries, 'Duplicate point rate row')
            require(all(number(r.get(a)) and 0 <= r[a] <= 1 for a in RATE_ARMS), 'Invalid rate')
            entries[k] = r
        require(set(entries) == {(*c, d) for c in CONTEXTS for d in DECODERS}, 'Incomplete point rate grid')
        return entries

    a, b, c = map(index, (reference, time, basis))
    observed = {label: index(rows) for label, rows in dict(em).items()}
    complete = bool(required_em) and set(observed) == set(required_em) and em_provenance_pass is True
    rows = []
    for key, ref in a.items():
        def delta(r):
            return r['full'] - r['independent_full']
        tv, bv = abs(delta(ref) - delta(b[key])), abs(delta(c[key]) - delta(b[key]))
        time_rates = {arm: abs(ref[arm] - b[key][arm]) for arm in RATE_ARMS}
        basis_rates = {arm: abs(c[key][arm] - b[key][arm]) for arm in RATE_ARMS}
        absolute = max(*time_rates.values(), *basis_rates.values())
        contributions = {label: abs(delta(ref) - delta(grid[key])) for label, grid in observed.items()}
        em_rates = {label: {arm: abs(ref[arm] - grid[key][arm]) for arm in RATE_ARMS} for label, grid in observed.items()}
        rate_margins = {arm: math.fsum([time_rates[arm], basis_rates[arm], *(row[arm] for row in em_rates.values())])
                        for arm in RATE_ARMS} if complete else None
        margin = math.fsum(contributions.values())
        absolute_pass = complete and max(rate_margins.values()) <= 2e-4
        passed = absolute_pass and tv + bv <= 4e-5 and margin <= 4e-5 and delta(ref) + tv + bv + margin <= 4e-4
        rows.append(dict(basis=key[0], bridge=key[1], leaked_one=key[2], decoder=key[3], full_minus_matched=delta(ref),
                         time_contrast_variation=tv, basis_contrast_variation=bv, absolute_rate_variation=absolute,
                         time_rate_variations=time_rates, basis_rate_variations=basis_rates, em_rate_variations=em_rates,
                         observed_rate_margins=rate_margins, absolute_rate_budget_pass=absolute_pass,
                         em_contrast_variations=contributions, observed_em_margin=margin if complete else None,
                         working_upper_contrast=delta(ref) + tv + bv + margin if complete else None, passed=passed))
    admitted = gate_pass is True and interface_pass is True and all(r['passed'] for r in rows)
    return dict(status='ADMITTED_TESTED_POINT' if admitted else 'DIAGNOSTIC_ONLY', admitted=admitted,
                gate_pass=gate_pass, interface_pass=interface_pass, em_precision_evidence_complete=complete,
                comparisons=rows, safe_spacing_um=None, distance_factor_two_threshold_um=None)
