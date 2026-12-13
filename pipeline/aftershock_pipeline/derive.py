"""Spec §4.4 rules; missing values propagate instead of becoming facts."""
import re
import math

SEISMIC = re.compile(r'soft.?story|seismic|retrofit|ordinance 66-13|shear wall|moment frame|foundation bolt', re.I)

def number(value, *, integer=False):
    if value is None or value == '' or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (ValueError, TypeError):
        return None
    if not math.isfinite(result) or result <= 0 or (integer and not result.is_integer()):
        return None
    return int(result) if integer else result

def seismic_permits(rows):
    return [p for p in rows if SEISMIC.search(p.get('description') or '')]

def retrofit_status(status, permits):
    if re.search(r'work complete', status or '', re.I):
        return 'completed'
    if any(p.get('completed_date') or (p.get('status') or '').lower() in {'complete', 'completed'} for p in permits):
        return 'completed'
    if any((p.get('status') or '').lower() in {'filed', 'issued', 'approved', 'active - issued', 'active - not issued'} for p in permits):
        return 'in_progress'
    return 'none_found'

def structural_system(material, residential, stories, units, listed, area, year, masonry_infilled=False):
    if material == 'wood':
        if listed or (residential and stories is not None and units is not None and stories >= 3 and units >= 5):
            return 'W1A'
        return None if area is None else ('W1' if area <= 279 else 'W2')
    if material == 'concrete':
        return 'C3' if year and year < 1940 and masonry_infilled else 'C1'
    return {'masonry': 'URM', 'steel': 'S1'}.get(material)

def hazus_type(system, stories):
    if system in {'W1', 'W1A', 'W2'}:
        return 'W1' if system == 'W1A' else system
    if not stories or not system:
        return None
    if system == 'URM':
        return 'URML' if stories <= 2 else 'URMM'
    if system in {'C1', 'S1'} and stories <= 7:
        return system + ('L' if stories <= 3 else 'M')
    return None

def code_level(year, retrofit):
    if year is None:
        return None
    level = 'pre' if year < 1941 else 'moderate' if year <= 1975 else 'high'
    return {'pre': 'moderate', 'moderate': 'high', 'high': 'high'}[level] if retrofit == 'completed' else level

def site_class(vs30):
    if vs30 is None or not math.isfinite(vs30) or vs30 <= 0:
        return None
    return 'A' if vs30 > 1500 else 'B' if vs30 > 760 else 'C' if vs30 > 360 else 'D' if vs30 >= 180 else 'E'
