"use client";
import { FACT_LABELS, FOLLOW_UPS, STATUS_LABELS, type Fixture } from "@/lib/types";
import s from "./ui.module.css";

export function Report({ data }: { data: Fixture }) {
  const { facts } = data.building;
  const gaps = facts.filter((f) => f.status !== "documented");
  const documented = facts.filter((f) => f.status === "documented");
  return (
    <section className={s.card} aria-labelledby="report-h" data-testid="report">
      <h2 id="report-h">Follow-up checklist</h2>
      <p>Use this checklist to ask a qualified structural engineer or the building department. It does not give repair instructions.</p>
      <h3>Documented facts</h3>
      {documented.length ? (
        <ul>{documented.map((f) => <li key={f.key}>{FACT_LABELS[f.key] ?? f.key}: {f.value} {f.source_url && <a href={f.source_url} target="_blank" rel="noreferrer">({f.source_title || "source"})</a>}</li>)}</ul>
      ) : <p className={s.muted}>None yet.</p>}
      <h3>Questions to ask</h3>
      <ul className={s.checklist} data-testid="checklist">
        {gaps.map((f) => (
          <li key={f.key}><label><input type="checkbox" /> <strong>{FACT_LABELS[f.key] ?? f.key}</strong> ({STATUS_LABELS[f.status]}): {FOLLOW_UPS[f.key] ?? "Ask whether a documented source exists for this field."}</label></li>
        ))}
      </ul>
      <h3>Scenario assumptions</h3>
      <ul>{data.scenario.assumptions.map((a) => <li key={a}>{a}</li>)}</ul>
      <p className={s.warn}><strong>Limitations:</strong> Built from public records that may be incomplete or outdated. The shake scenario is an illustrative model, {data.scenario.validation_note.toLowerCase()}. Nothing here is a safety verdict or engineering advice.</p>
      <button onClick={() => window.print()} className={s.noPrint}>Print or save as PDF</button>
    </section>
  );
}
