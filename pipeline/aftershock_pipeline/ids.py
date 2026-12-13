"""Block/lot normalization.

The city's datasets disagree on block/lot formatting: the assessor roll and the
DBI permit table pad them (``0093`` / ``010``, ``2133A`` / ``002H``), the
soft-story table strips leading zeros (``1702`` / ``43``), PermitSF stores one
seven-character ``parcel_number`` (``0241025``), and the footprint table stores
``SF`` + block + lot in ``mblr``. Everything is normalized to the assessor form.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_PART = re.compile(r"^\s*0*(\d+)([A-Za-z]?)\s*$")


def _pad(raw: str, width: int) -> str:
    match = _PART.match(str(raw))
    if not match:
        raise ValueError(f"not a block/lot part: {raw!r}")
    digits, suffix = match.groups()
    return digits.zfill(width) + suffix.upper()


@dataclass(frozen=True, order=True)
class BlockLot:
    block: str  # 4 digits + optional letter, e.g. "0093", "2133A"
    lot: str  # 3 digits + optional letter, e.g. "010", "002H"

    @classmethod
    def parse(cls, block: str, lot: str) -> "BlockLot":
        return cls(_pad(block, 4), _pad(lot, 3))

    @classmethod
    def from_text(cls, text: str) -> "BlockLot":
        """Parse ``"0093/010"``, ``"0093 010"`` or ``"0093-010"``."""
        parts = re.split(r"[\s/\-]+", text.strip())
        if len(parts) != 2:
            raise ValueError(f"expected 'block/lot', got {text!r}")
        return cls.parse(*parts)

    @property
    def building_id(self) -> str:
        return f"sf-{self.block.lower()}-{self.lot.lower()}"

    @property
    def parcel_number(self) -> str:
        """Seven-character APN used by the assessor roll and PermitSF (no separator)."""
        return f"{self.block}{self.lot}"

    @property
    def mblr(self) -> str:
        """Key used by the DataSF building footprint table (``ynuv-fyni``)."""
        return f"SF{self.block}{self.lot}"

    def __str__(self) -> str:
        return f"{self.block}/{self.lot}"
