"""Shortlist demo buildings (spec 4.3) from the soft-story list joined to the latest assessor roll.

Usage (from pipeline/):  uv run python scripts/select_candidates.py

Prints candidates per demo role. The final picks, with a reason per line, go in
demo_ids.txt; they are hand-checked (permits read one by one) before they are used.
"""

from __future__ import annotations



import duckdb

from aftershock_pipeline.ids import BlockLot
from aftershock_pipeline.sources import records, socrata


def main() -> None:
    year = records.latest_roll_year()
    soft = records.soft_story_all().rows
    for r in soft:
        bl = BlockLot.parse(r["block"], r["lot"])
        r["bl"] = str(bl)
    # residential-ish wood or concrete/masonry, 2-6 stories, from the latest roll
    roll, _ = socrata.query(
        records.ASSESSOR,
        where=(f"closed_roll_year='{year}' AND number_of_stories >= 2 AND number_of_stories <= 6 "
               "AND number_of_units >= 4"),
        select="block,lot,property_location,use_definition,construction_type,year_property_built,"
               "number_of_stories,number_of_units,property_area,the_geom",
        limit=200000,
    )
    for r in roll:
        r["bl"] = str(BlockLot.parse(r["block"], r["lot"]))
        r["address"] = records.parse_property_location(r.get("property_location", ""))
        geom = r.pop("the_geom", None)
        r["lon"], r["lat"] = (geom["coordinates"] if geom else (None, None))
    con = duckdb.connect()
    con.execute("CREATE TABLE soft(bl VARCHAR, status VARCHAR, tier VARCHAR, address VARCHAR)")
    con.executemany("INSERT INTO soft VALUES (?,?,?,?)", [(r["bl"], r.get("status"), r.get("tier"), r.get("address")) for r in soft])
    con.execute("""CREATE TABLE roll(bl VARCHAR, address VARCHAR, use VARCHAR, ctype VARCHAR, yr INT,
                   stories INT, units INT, sqft DOUBLE, lon DOUBLE, lat DOUBLE)""")
    con.executemany("INSERT INTO roll VALUES (?,?,?,?,?,?,?,?,?,?)", [
        (r["bl"], r["address"], r.get("use_definition"), r.get("construction_type"),
         int(r["year_property_built"]) if r.get("year_property_built") else None,
         int(float(r["number_of_stories"])), int(float(r["number_of_units"])),
         float(r.get("property_area") or 0), r["lon"], r["lat"]) for r in roll])
    print(f"roll year {year}: {len(roll)} parcels with 2-6 stories and >= 4 units; soft-story rows {len(soft)}")

    def show(title: str, sql: str) -> None:
        print(f"\n== {title}")
        for row in con.execute(sql).fetchall():
            print("  ", row)

    base = "SELECT r.bl, r.address, r.use, r.ctype, r.yr, r.stories, r.units, r.sqft, s.status, s.tier FROM roll r"
    show("soft-story, NON-COMPLIANT, wood, 3-4 stories",
         f"{base} JOIN soft s USING (bl) WHERE s.status ILIKE 'non%' AND r.ctype IN ('D','WOO') "
         "AND r.stories BETWEEN 3 AND 4 ORDER BY r.units DESC LIMIT 40")
    show("soft-story, WORK COMPLETE, wood, 3-4 stories, 1905-1930, 6-12 units (sample)",
         f"{base} JOIN soft s USING (bl) WHERE s.status ILIKE 'work complete%' AND r.ctype IN ('D','WOO') "
         "AND r.stories BETWEEN 3 AND 4 AND r.yr BETWEEN 1905 AND 1930 AND r.units BETWEEN 6 AND 12 "
         "ORDER BY random() LIMIT 25")
    show("modern (>= 1995), wood, 3-4 stories, >= 5 units, not on soft-story list",
         f"{base} LEFT JOIN soft s USING (bl) WHERE s.bl IS NULL AND r.ctype IN ('D','WOO') AND r.yr >= 1995 "
         "AND r.stories BETWEEN 3 AND 4 AND r.units BETWEEN 5 AND 20 AND r.use ILIKE '%resid%' ORDER BY r.yr DESC LIMIT 25")
    show("pre-1940 wood, not on soft-story list, 2-3 stories, 4-6 units",
         f"{base} LEFT JOIN soft s USING (bl) WHERE s.bl IS NULL AND r.ctype IN ('D','WOO') AND r.yr < 1940 "
         "AND r.stories BETWEEN 2 AND 3 AND r.units BETWEEN 4 AND 6 ORDER BY random() LIMIT 15")
    show("concrete (B) or masonry (C), 3-6 stories, residential",
         f"{base} LEFT JOIN soft s USING (bl) WHERE r.ctype IN ('B','C','REI') AND r.use ILIKE '%resid%' "
         "ORDER BY r.ctype, r.yr LIMIT 30")


if __name__ == "__main__":
    main()
