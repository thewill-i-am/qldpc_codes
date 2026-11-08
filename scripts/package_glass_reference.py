"""Publish/restore the exact h12/p2 reference with standard-library-only hash checks."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parents[1]
CASE = Path('results/glass_convergence/GC_2026-11-06_glass-convergence/cases/h12_p2')
RECORD = ROOT / 'docs/experiments/GC_2026-11-06_glass-convergence'
ARTIFACTS = ROOT / 'data/artifacts/glass-h12-p2'


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            digest.update(block)
    return digest.hexdigest()


def load(path):
    return json.loads(path.read_text())


def write_once(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')


def pack():
    case = ROOT / CASE
    inventory = load(RECORD / 'raw_inventory.json')
    # First anchor the inventory itself in the committed compact export.
    manifest = load(RECORD / 'EXPORT_MANIFEST.json')['files']
    if sha(RECORD / 'raw_inventory.json') != manifest['raw_inventory.json']:
        raise ValueError('Reference inventory changed')
    paths = sorted(p for p in case.rglob('*') if p.is_file())
    entries = {}
    for path in paths:
        key = str(path.relative_to(case.parent.parent))
        digest = sha(path)
        if inventory.get(key) != digest:
            raise ValueError(f'Unverified raw reference: {key}')
        entries[str(path.relative_to(ROOT))] = dict(sha256=digest, bytes=path.stat().st_size)
    config = load(case / 'config.json')
    expected_mesh = load(case / 'registration.json')['mesh_sha256']
    if sha(case / 'export/layered.msh') != expected_mesh:
        raise ValueError('Exact Gmsh reference mesh changed')
    if load(case / 'result.json')['status'] != 'PASS':
        raise ValueError('Expected completed p2 reference')
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    archive = ARTIFACTS / 'reference.tar.gz'
    # Fixed archive metadata keeps packaging reproducible across Windows/Linux.
    with archive.open('xb') as raw, gzip.GzipFile(filename='', fileobj=raw, mode='wb', mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode='w|', format=tarfile.PAX_FORMAT) as tar:
            for path in paths:
                info = tarfile.TarInfo(str(path.relative_to(ROOT)))
                info.size = path.stat().st_size
                info.mode = 0o644
                info.mtime = 0
                with path.open('rb') as stream:
                    tar.addfile(info, stream)
    if archive.stat().st_size >= 50*1024**2:
        raise ValueError('Archive exceeds 50 MiB publication target; do not commit automatically')
    write_once(ARTIFACTS / 'manifest.json', dict(format=1, scope='Exact h12/p2 raw case only; no other GC cases or solver binaries',
        archive=archive.name, archive_sha256=sha(archive), archive_bytes=archive.stat().st_size,
        case=str(CASE), mesh_sha256=expected_mesh, files=entries,
        original_config_mesh_path=config['Model']['Mesh'],
        original_configuration_note='Absolute paths are historical provenance. Generate new relocated configs separately; do not edit the originals.',
        reference_inventory_sha256=sha(RECORD / 'raw_inventory.json')))
    print(json.dumps(dict(status='PACKAGED', files=len(entries), archive_MiB=archive.stat().st_size/1024**2,
        mesh_sha256=expected_mesh), indent=2))


def verify_archive(restore_root=None):
    manifest = load(ARTIFACTS / 'manifest.json')
    archive = ARTIFACTS / manifest['archive']
    if sha(archive) != manifest['archive_sha256']:
        raise ValueError('Archive checksum mismatch')
    expected = manifest['files']
    seen = set()
    with tarfile.open(archive, 'r:gz') as tar:
        for member in tar:
            if not member.isfile() or member.name not in expected or member.name in seen:
                raise ValueError(f'Unexpected/duplicate archive member: {member.name}')
            relative = Path(member.name)
            if relative.is_absolute() or '..' in relative.parts:
                raise ValueError('Archive path escapes destination')
            seen.add(member.name)
            data = tar.extractfile(member).read()
            if len(data) != expected[member.name]['bytes'] or hashlib.sha256(data).hexdigest() != expected[member.name]['sha256']:
                raise ValueError(f'Member checksum mismatch: {member.name}')
            if restore_root is not None:
                destination = restore_root / relative
                # Refuse symlink traversal or replacing existing scientific data.
                for ancestor in [destination, *destination.parents]:
                    if ancestor == restore_root.parent:
                        break
                    if ancestor.is_symlink():
                        raise ValueError(f'Symlink in extraction path: {ancestor}')
                if destination.exists():
                    if sha(destination) != expected[member.name]['sha256']:
                        raise ValueError(f'Existing file differs: {destination}')
                else:
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    with destination.open('xb') as stream:
                        stream.write(data)
    if seen != set(expected):
        raise ValueError('Archive is missing required members')
    print(json.dumps(dict(status='VERIFIED' if restore_root is None else 'RESTORED_AND_VERIFIED',
        files=len(seen), root=str(restore_root) if restore_root else None,
        exact_mesh_sha256=manifest['mesh_sha256'], simulation_executions=0), indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['pack', 'verify', 'restore'])
    parser.add_argument('--root', type=Path, default=ROOT, help='Existing repository root for restoring original relative paths')
    args = parser.parse_args()
    if args.action == 'pack':
        pack()
    else:
        if args.action == 'restore' and not args.root.is_dir():
            parser.error('--root must be an existing directory')
        verify_archive(args.root.resolve() if args.action == 'restore' else None)
