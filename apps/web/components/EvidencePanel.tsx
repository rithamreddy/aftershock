import { FACT_LABELS, type Fact } from "@/lib/types";
import { StatusBadge } from "./StatusBadge";
import s from "./ui.module.css";

export function EvidencePanel({ facts }: { facts: Fact[] }) {
  return (
    <section className={s.card} aria-labelledby="evidence-h" data-testid="evidence-panel">
      <h2 id="evidence-h">Evidence and gaps</h2>
      <table className={s.table}>
        <thead>
          <tr><th scope="col">Field</th><th scope="col">Status</th><th scope="col">Value</th><th scope="col">Source</th></tr>
        </thead>
        <tbody>
          {facts.map((f) => (
            <tr key={f.key} data-testid="fact-row">
              <th scope="row">{FACT_LABELS[f.key] ?? f.key}</th>
              <td><StatusBadge status={f.status} /></td>
              <td>
                {f.value || <span className={s.muted}>Not available</span>}
                {f.notes && <div className={s.small}>{f.notes}</div>}
                {f.key === "permit_records" && (
                  <div className={s.small}>“Not found” means not found in the sources checked. It does not prove no work occurred.</div>
                )}
              </td>
              <td>
                {f.source_url ? (
                  <a href={f.source_url} target="_blank" rel="noreferrer">{f.source_title || "Source"}</a>
                ) : (
                  <span className={s.muted}>No source</span>
                )}
                {(f.source_published_at || f.source_checked_at) && (
                  <div className={s.small}>
                    {f.source_published_at && <>Published {f.source_published_at}. </>}
                    {f.source_checked_at && <>Checked {f.source_checked_at}.</>}
                  </div>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
