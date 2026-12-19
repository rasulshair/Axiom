"""Pin immutable historical source identities independently of later compiler edits."""
import json
from pathlib import Path

MANIFEST = Path(__file__).resolve().parents[1] / 'metrics/verification/compiled-parallel-provenance.json'


def matches(header, kind, paths):
    # The recorder captured its parent revision before publishing the
    # measured source. The manifest was verified against the actual
    # published tree, ac57c96, not against a newer compiler.
    manifest = json.loads(MANIFEST.read_text())
    pin = manifest['archives'][kind]
    return (manifest['measured_revision'] == 'ac57c965a4b407dfbcff06399201c1ade8acf6e1'
            and pin['recorded_parent'] == '21cab86b4427a908230d9973e17d2f458671acc9'
            and set(pin['source_hashes']) == set(paths)
            and header['revision'] == pin['recorded_parent']
            and header['source_hashes'] == pin['source_hashes'])
