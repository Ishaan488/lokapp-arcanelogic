import { AlertTriangle, CheckCircle2, Clock } from "lucide-react";
import { SLA_META } from "../lib/status";
import type { ComplaintSlaInfo } from "../types/api";

export function SlaBadge({ sla }: { sla: ComplaintSlaInfo }) {
  if (sla.sla_status === "EXEMPT") {
    return null;
  }

  const meta = SLA_META[sla.sla_status];
  let text = meta.label;
  if (sla.sla_status === "ON_TRACK" && sla.remaining_hours !== null) {
    text = `SLA: ${sla.remaining_hours.toFixed(1)}h left`;
  } else if (sla.sla_status === "APPROACHING_DEADLINE" && sla.remaining_hours !== null) {
    text = `Approaching SLA · ${sla.remaining_hours.toFixed(1)}h left`;
  } else if (sla.sla_status === "OVERDUE" && sla.overdue_hours !== null) {
    const levelText = sla.escalation_level > 0 ? ` · L${sla.escalation_level}` : "";
    text = `Overdue ${sla.overdue_hours.toFixed(1)}h${levelText}`;
  } else if (sla.sla_status === "BREACHED_RESOLVED" && sla.overdue_hours !== null) {
    text = `Resolved Late (+${sla.overdue_hours.toFixed(1)}h)`;
  }

  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold ring-1 ring-inset ${meta.badgeClass}`}
    >
      {sla.sla_status === "OVERDUE" || sla.sla_status === "APPROACHING_DEADLINE" ? (
        <AlertTriangle className="h-3 w-3 shrink-0" />
      ) : sla.sla_status === "MET" ? (
        <CheckCircle2 className="h-3 w-3 shrink-0" />
      ) : (
        <Clock className="h-3 w-3 shrink-0" />
      )}
      {text}
    </span>
  );
}
