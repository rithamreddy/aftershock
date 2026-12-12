import { STATUS_LABELS, type FactStatus } from "@/lib/types";
import s from "./ui.module.css";

export function StatusBadge({ status }: { status: FactStatus }) {
  return (
    <span className={`${s.badge} ${s[status]}`} data-testid="status-badge">
      {STATUS_LABELS[status]}
    </span>
  );
}
