import type { Fixture } from "@/lib/types";
import { StatusBadge } from "./StatusBadge";
import s from "./ui.module.css";

export function BuildingCard({ building }: { building: Fixture["building"] }) {
  const status = building.facts.find((f) => f.key === "soft_story_program_status");
  return (
    <section className={s.card} aria-labelledby="profile-h" data-testid="building-card">
      <h2 id="profile-h">Public-record building profile</h2>
      <p className={s.address}>{building.address || "Address not yet verified"}</p>
      <dl className={s.kv}>
        <dt>Parcel</dt>
        <dd>{building.parcel_id ?? "Unknown"}</dd>
        <dt>Soft-story program status</dt>
        <dd>
          {status?.value || "Not yet verified"} {status && <StatusBadge status={status.status} />}
        </dd>
      </dl>
      <p className={s.note}>This record may be incomplete or outdated. Program inclusion alone does not show present danger, noncompliance, or a lack of retrofit.</p>
    </section>
  );
}
