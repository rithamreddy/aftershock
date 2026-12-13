"""AFTERSHOCK data pipeline (spec v2, Role A).

Fetches San Francisco public records, joins them on block/lot, applies the
derivation rules of spec section 4.4, and writes one JSON file per building
that validates against ``shared/schema/building.schema.json``.
"""

from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
PIPELINE_DIR = PACKAGE_DIR.parent
REPO_ROOT = PIPELINE_DIR.parent
CACHE_DIR = PIPELINE_DIR / ".cache"
SCHEMA_DIR = REPO_ROOT / "shared" / "schema"
BUILDINGS_DIR = REPO_ROOT / "apps" / "web" / "data" / "buildings"
GROUND_MOTIONS_DIR = REPO_ROOT / "apps" / "web" / "data" / "ground_motions"
CUBICASA_DIR = PIPELINE_DIR / "data" / "cubicasa_subset"
