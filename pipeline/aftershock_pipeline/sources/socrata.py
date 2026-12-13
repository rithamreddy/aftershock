"""SoQL access to DataSF (Socrata). DataSF moved from data.sfgov.org to data.sf.gov in 2026."""

from __future__ import annotations

from typing import Any

from ..http import Fetched, fetch

DATASF = "https://data.sf.gov"


def resource_url(dataset_id: str) -> str:
    return f"{DATASF}/resource/{dataset_id}.json"


def dataset_page(dataset_id: str) -> str:
    return f"{DATASF}/d/{dataset_id}"


def query(dataset_id: str, *, where: str | None = None, select: str | None = None,
          order: str | None = None, group: str | None = None, limit: int = 50000) -> tuple[list[dict[str, Any]], Fetched]:
    params: dict[str, Any] = {"$limit": limit}
    if where:
        params["$where"] = where
    if select:
        params["$select"] = select
    if order:
        params["$order"] = order
    if group:
        params["$group"] = group
    fetched = fetch(resource_url(dataset_id), params)
    rows = fetched.json()
    if not isinstance(rows, list):
        raise RuntimeError(f"unexpected Socrata response for {dataset_id}: {str(rows)[:300]}")
    return rows, fetched


def quote(value: str) -> str:
    return "'" + str(value).replace("'", "''") + "'"
