from pathlib import Path
import json
from jsonschema import Draft202012Validator, FormatChecker
from shapely.geometry import shape
ROOT = Path(__file__).resolve().parents[2]
FIELD_NAMES = 'block_lot year_built stories units use construction_class floor_area_m2 height_m footprint soft_story_listed soft_story_tier soft_story_status seismic_permits retrofit_status structural_system hazus_type code_level vs30_mps site_class liquefaction_zone landslide_zone nearest_fault floor_plans'.split()

def validate(building):
    schema = json.loads((ROOT/'shared/schema/building.schema.json').read_text())
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(building)
    for name, field in building['fields'].items():
        if field['source_id'] not in building['sources']:
            raise ValueError(f'{name}: missing source')
        if field['provenance'] in {'derived', 'default'} and not field['rule']:
            raise ValueError(f'{name}: missing derivation rule')
        if field['value'] is not None and field['provenance'] == 'documented' and not field['source_record_url']:
            raise ValueError(f'{name}: missing record URL')
    footprint = building['fields']['footprint']['value']
    if footprint and (not shape(footprint).is_valid or shape(footprint).is_empty):
        raise ValueError('Invalid footprint')
    plans = building['fields']['floor_plans']['value']
    stories = building['fields']['stories']['value']
    if plans is not None and sorted(p['story'] for p in plans) != list(range(1, stories + 1)):
        raise ValueError('One plan per story required')

def release_errors(buildings):
    errors = []
    if len(buildings) != 8:
        errors.append('Exactly 8 reviewed buildings required')
    for b in buildings:
        f = b['fields']
        for name in ['year_built', 'stories', 'footprint', 'floor_plans', 'structural_system', 'site_class']:
            if f[name]['value'] is None:
                errors.append(f"{b['id']}: unresolved {name}")
        if b['demo_role'].startswith('hero_') and sum(v['provenance'] == 'documented' and v['value'] is not None for v in f.values()) < 10:
            errors.append(f"{b['id']}: fewer than 10 documented fields")
    roles = [b['demo_role'] for b in buildings]
    for role in ['hero_unretrofitted', 'hero_retrofitted', 'hero_modern']:
        if roles.count(role) != 1:
            errors.append(f'Exactly one {role} required')
    return errors
