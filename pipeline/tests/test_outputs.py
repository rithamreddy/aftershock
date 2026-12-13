"""The generated files: schema validity and the invariants the engine relies on."""

import json

import jsonschema
import pytest

from aftershock_pipeline import BUILDINGS_DIR, GROUND_MOTIONS_DIR, SCHEMA_DIR

BUILDINGS = sorted(BUILDINGS_DIR.glob("sf-*.json"))
MOTIONS = sorted(GROUND_MOTIONS_DIR.glob("*.json"))


def validator(name):
    schema = json.loads((SCHEMA_DIR / name).read_text())
    cls = jsonschema.validators.validator_for(schema)
    cls.check_schema(schema)
    return cls(schema, format_checker=cls.FORMAT_CHECKER)


def test_eight_buildings_and_three_motions():
    assert len(BUILDINGS) == 8 and len(MOTIONS) == 3


@pytest.mark.parametrize("path", BUILDINGS, ids=lambda p: p.stem)
def test_building_matches_schema(path):
    errors = list(validator("building.schema.json").iter_errors(json.loads(path.read_text())))
    assert not errors, [e.message for e in errors[:5]]


@pytest.mark.parametrize("path", MOTIONS, ids=lambda p: p.stem)
def test_ground_motion_matches_schema(path):
    gm = json.loads(path.read_text())
    errors = list(validator("ground_motion.schema.json").iter_errors(gm))
    assert not errors, [e.message for e in errors[:5]]
    assert gm["pga_g"] == pytest.approx(max(abs(a) for a in gm["accel"]), abs=1e-5)
    assert len(gm["accel"]) * gm["dt_s"] <= 40.0 + gm["dt_s"]
    assert "@" not in path.read_text()


@pytest.mark.parametrize("path", BUILDINGS, ids=lambda p: p.stem)
def test_building_invariants(path):
    b = json.loads(path.read_text())
    f = b["fields"]
    for name, field in f.items():
        assert field["source_id"] is None or field["source_id"] in b["sources"], name
    plans = f["floor_plans"]["value"]
    assert [p["story"] for p in plans] == list(range(1, f["stories"]["value"] + 1))
    if f["soft_story_listed"]["value"]:
        assert plans[0]["source"] == "typology:garage_ground_floor"
        assert plans[0]["openings_front_ratio"] == 0.8


def test_index_lists_heroes_first():
    index = json.loads((BUILDINGS_DIR / "index.json").read_text())
    assert [e["demo_role"] for e in index[:3]] == ["hero_unretrofitted", "hero_retrofitted", "hero_modern"]
    assert {e["id"] for e in index} == {p.stem for p in BUILDINGS}
