"""CESMD strong-motion records -> ``apps/web/data/ground_motions/<id>.json`` (spec 3.2 and 5.6).

    CESMD_EMAIL=<registered address> uv run python -m aftershock_pipeline.ground_motions

CESMD only serves record files to a registered e-mail (register at
https://strongmotioncenter.org/cgi-bin/CESMD/register.pl), so the address is read from the
environment and never written anywhere. Raw downloads are cached in ``pipeline/.cache/cesmd``.

Processing, all recorded in each output file's ``processing`` block:

1. Parse the CSMIP Volume 2 file (instrument- and baseline-corrected acceleration, 8F10 blocks,
   cm/s2) and convert to g with g = 980.665 cm/s2.
2. Keep the horizontal component with the larger peak.
3. Trim to the strong-shaking window: from 1 s before 0.1 % of the Arias intensity to 3 s after
   99.5 %, capped at 40 s (the engine's performance budget, spec 3.3), with 0.5 s cosine tapers.
   The trimmed record keeps more than 99 % of the Arias intensity; the exact share is stored.
"""

from __future__ import annotations

import io
import json
import math
import os
import re
import sys
import zipfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from . import CACHE_DIR, GROUND_MOTIONS_DIR
from .http import fetch

G_CM_S2 = 980.665
MAX_DURATION_S = 40.0
TAPER_S = 0.5
CESMD_RECORDS = "https://www.strongmotioncenter.org/wserv/records/query"


@dataclass
class Channel:
    name: str  # e.g. "90 DEG", "360 DEG", "UP"
    dt: float
    accel_g: list[float]
    header_peak_cm_s2: float | None

    @property
    def horizontal(self) -> bool:
        return "UP" not in self.name.upper() and "DOWN" not in self.name.upper()

    @property
    def pga_g(self) -> float:
        return max(abs(a) for a in self.accel_g)

    @property
    def component(self) -> str:
        m = re.search(r"(\d+)", self.name)
        return f"{int(m.group(1)):03d}" if m else self.name.lower()


_POINTS = re.compile(r"^\s*(\d+)\s+points of accel data equally spaced at\s+([\d.]+)\s*sec", re.I)
_CHAN = re.compile(r"^Chan\s+\d+:\s*(.+?)\s*$", re.I)
_PEAK = re.compile(r"Peak acceleration\s*=\s*(-?[\d.]+)", re.I)


def parse_v2(text: str) -> list[Channel]:
    """Parse every channel of a CSMIP V2 file (fixed-width 8F10 numeric blocks)."""
    lines = text.splitlines()
    channels: list[Channel] = []
    name, peak = None, None
    i = 0
    while i < len(lines):
        line = lines[i]
        m_chan = _CHAN.match(line)
        if m_chan and name is None:
            name = re.sub(r"\s+", " ", m_chan.group(1)).upper()
        m_peak = _PEAK.search(line)
        if m_peak and peak is None:
            peak = float(m_peak.group(1))
        m = _POINTS.match(line)
        if m:
            n, dt = int(m.group(1)), float(m.group(2))
            values: list[float] = []
            i += 1
            while len(values) < n and i < len(lines):
                row = lines[i].rstrip("\n")
                for k in range(0, 80, 10):
                    cell = row[k:k + 10].strip()
                    if cell:
                        values.append(float(cell))
                i += 1
            if len(values) != n:
                raise ValueError(f"channel {name}: expected {n} values, read {len(values)}")
            channels.append(Channel(name or f"chan{len(channels) + 1}", dt, [v / G_CM_S2 for v in values], peak))
            name, peak = None, None
            continue
        if line.startswith("/&"):
            name, peak = None, None
        i += 1
    return channels


def arias_cumulative(accel_g: list[float], dt: float) -> list[float]:
    """Cumulative Arias intensity (proportional; constant pi/2g dropped)."""
    out, s = [], 0.0
    for a in accel_g:
        s += a * a * dt
        out.append(s)
    return out


def trim(accel_g: list[float], dt: float) -> tuple[list[float], dict[str, Any]]:
    cum = arias_cumulative(accel_g, dt)
    total = cum[-1]
    i0 = next(i for i, v in enumerate(cum) if v >= 0.001 * total)
    i1 = next(i for i, v in enumerate(cum) if v >= 0.995 * total)
    start = max(0, i0 - int(round(1.0 / dt)))
    end = min(len(accel_g), i1 + int(round(3.0 / dt)) + 1)
    end = min(end, start + int(round(MAX_DURATION_S / dt)))
    seg = accel_g[start:end]
    nt = int(round(TAPER_S / dt))
    out = list(seg)
    for k in range(min(nt, len(out) // 2)):
        w = 0.5 * (1 - math.cos(math.pi * k / nt))
        out[k] *= w
        out[-1 - k] *= w
    kept = sum(a * a for a in out) * dt / total
    return out, {
        "trim_start_s": round(start * dt, 3),
        "trim_end_s": round(end * dt, 3),
        "original_duration_s": round(len(accel_g) * dt, 3),
        "arias_kept_share": round(kept, 5),
        "taper_s": TAPER_S,
        "rule": "1 s before 0.1% to 3 s after 99.5% of Arias intensity, max 40 s, 0.5 s cosine tapers",
    }


@dataclass(frozen=True)
class RecordSpec:
    id_prefix: str
    event: str
    event_id: str
    cesmd_event: str
    station_name: str
    station_label: str
    station_code: str
    why: str


RECORDS = [
    RecordSpec("lomaprieta1989", "1989 Loma Prieta, M6.9", "NC216859", "LomaPrieta_17Oct1989",
               "San Francisco - Presidio", "San Francisco - Presidio (CSMIP 58222)", "58222",
               "Recorded in San Francisco during the 1989 Loma Prieta earthquake, 98 km from the epicentre, on a "
               "site-class C station (Vs30 594 m/s per CESMD)."),
    RecordSpec("northridge1994", "1994 Northridge, M6.7", "CI3144585", "Northridge_17Jan1994",
               "Sylmar - County Hospital Grounds",
               "Sylmar - County Hospital Parking Lot (CSMIP 24514 in the record header; CESMD station 24763)", "24763",
               "Near-fault record, 1.9 km from the rupture (CESMD), site class C (Vs30 430 m/s); the strongest "
               "shaking of the three."),
    RecordSpec("southnapa2014", "2014 South Napa, M6.0", "NC72282711", "SouthNapa_24Aug2014",
               "Napa - Napa College", "Napa - Napa College (CSMIP 68150)", "68150",
               "Bay Area record on a soil site (Vs30 300 m/s, class D), 6.4 km from the epicentre and 4.5 km from "
               "the rupture (CESMD)."),
]


def metadata_url(spec: RecordSpec) -> str:
    from urllib.parse import urlencode
    return f"{CESMD_RECORDS}?" + urlencode({"eventid": spec.event_id, "stname": spec.station_name, "rettype": "metadata",
                                             "format": "json", "groupby": "station", "sttype": "G"})


def download_v2(spec: RecordSpec, email: str) -> tuple[str, str]:
    """Return (V2 text, retrieved_at). The cache key excludes the e-mail."""
    cache = CACHE_DIR / "cesmd"
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / f"{spec.id_prefix}.V2"
    stamp = cache / f"{spec.id_prefix}.retrieved"
    if path.exists():
        return path.read_text(errors="replace"), stamp.read_text().strip()
    import httpx
    resp = httpx.get(CESMD_RECORDS, params={"eventid": spec.event_id, "stname": spec.station_name, "rettype": "dataset",
                                            "download": "P", "sttype": "G", "groupby": "station", "email": email},
                     timeout=300, follow_redirects=True)
    resp.raise_for_status()
    outer = zipfile.ZipFile(io.BytesIO(resp.content))
    inner_name = next(n for n in outer.namelist() if n.endswith(".zip"))
    inner = zipfile.ZipFile(io.BytesIO(outer.read(inner_name)))
    v2_name = next(n for n in inner.namelist() if n.upper().endswith(".V2"))
    text = inner.read(v2_name).decode("latin-1")
    path.write_text(text)
    stamp.write_text(date.today().isoformat())
    return text, date.today().isoformat()


def convert(spec: RecordSpec, v2_text: str, retrieved_at: str) -> dict[str, Any]:
    channels = [c for c in parse_v2(v2_text) if c.horizontal]
    if not channels:
        raise ValueError(f"{spec.id_prefix}: no horizontal channel")
    chan = max(channels, key=lambda c: c.pga_g)
    if chan.header_peak_cm_s2 is not None:
        parsed_peak = chan.pga_g * G_CM_S2
        if abs(parsed_peak - abs(chan.header_peak_cm_s2)) > 0.01 * abs(chan.header_peak_cm_s2):
            raise ValueError(f"{spec.id_prefix}: parsed peak {parsed_peak:.3f} != header {chan.header_peak_cm_s2}")
    accel, info = trim(chan.accel_g, chan.dt)
    return {
        "id": f"{spec.id_prefix}_ce{spec.station_code}_{chan.component}",
        "event": spec.event,
        "station": spec.station_label,
        "component": chan.component,
        "source_title": "CESMD (Center for Engineering Strong Motion Data), CSMIP processed Volume 2 record",
        "source_url": metadata_url(spec),
        "retrieved_at": retrieved_at,
        "dt_s": chan.dt,
        "units": "g",
        "pga_g": round(max(abs(a) for a in accel), 5),
        "accel": [round(a, 6) for a in accel],
        "processing": {
            "record_pga_g": round(chan.pga_g, 5),
            "header_peak_cm_s2": chan.header_peak_cm_s2,
            "components_available": [c.name for c in channels],
            "selection": "horizontal component with the larger peak",
            "why_this_record": spec.why,
            "gravity_cm_s2": G_CM_S2,
            **info,
        },
        "attribution": "Data from the California Strong Motion Instrumentation Program (CSMIP), California Geological "
                       "Survey, distributed by CESMD (strongmotioncenter.org).",
    }


def main() -> int:
    email = os.environ.get("CESMD_EMAIL")
    GROUND_MOTIONS_DIR.mkdir(parents=True, exist_ok=True)
    for spec in RECORDS:
        cached = (CACHE_DIR / "cesmd" / f"{spec.id_prefix}.V2").exists()
        if not cached and not email:
            print("set CESMD_EMAIL to a CESMD-registered address to download records", file=sys.stderr)
            return 2
        text, retrieved = download_v2(spec, email or "")
        gm = convert(spec, text, retrieved)
        (GROUND_MOTIONS_DIR / f"{gm['id']}.json").write_text(json.dumps(gm, separators=(",", ":")) + "\n")
        p = gm["processing"]
        print(f"{gm['id']}: pga {gm['pga_g']:.3f} g, dt {gm['dt_s']} s, {len(gm['accel'])} samples "
              f"({p['trim_start_s']}-{p['trim_end_s']} s of {p['original_duration_s']} s, Arias kept {p['arias_kept_share']:.4f})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
