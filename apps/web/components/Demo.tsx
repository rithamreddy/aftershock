"use client";
import { useState } from "react";
import type { Fixture } from "@/lib/types";
import { BuildingCard } from "./BuildingCard";
import { EvidencePanel } from "./EvidencePanel";
import { Report } from "./Report";
import { Scenario } from "./Scenario";
import s from "./ui.module.css";

export function Demo({ data }: { data: Fixture }) {
  const [open, setOpen] = useState(false);
  const placeholder = !data.building.address;
  return (
    <>
      <section className={`${s.card} ${s.noPrint}`} aria-labelledby="find-h">
        <h2 id="find-h">Find a building</h2>
        <p>This prototype covers one prepared San Francisco soft-story property.</p>
        <button onClick={() => setOpen(true)} disabled={open} data-testid="open-demo">Open demo building</button>
      </section>
      {open && (
        <>
          {placeholder && (
            <p className={s.warn} role="status" data-testid="placeholder-banner">
              Placeholder data. The verified building record has not been added yet, so every field shows as Unknown.
            </p>
          )}
          <BuildingCard building={data.building} />
          <EvidencePanel facts={data.building.facts} />
          <Scenario scenario={data.scenario} />
          <Report data={data} />
        </>
      )}
    </>
  );
}
