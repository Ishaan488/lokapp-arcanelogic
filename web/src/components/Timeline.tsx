import { ArrowRight, Clock } from "lucide-react";
import { EVENT_LABELS, formatDateTime, ROLE_LABELS, STATUS_META } from "../lib/status";
import type { ComplaintEventPublic, ComplaintEventStaff } from "../types/api";

type TimelineItem = ComplaintEventPublic | ComplaintEventStaff;

function isStaffEvent(ev: TimelineItem): ev is ComplaintEventStaff {
  return "actor" in ev;
}

export function Timeline({ events }: { events: TimelineItem[] }) {
  if (events.length === 0) {
    return <p className="text-sm text-slate-500">No timeline events recorded yet.</p>;
  }

  return (
    <ol className="relative ml-2 space-y-5 border-l-2 border-slate-200 pl-6">
      {events.map((ev) => {
        const dotColor = ev.to_status
          ? STATUS_META[ev.to_status].pinColor
          : "#64748b";
        return (
          <li key={ev.id} className="relative">
            <span
              className="absolute -left-[31px] top-1 h-3.5 w-3.5 rounded-full border-2 border-white shadow-sm"
              style={{ backgroundColor: dotColor }}
            />
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-semibold text-slate-900">
                {EVENT_LABELS[ev.event_type]}
              </span>
              {ev.from_status && ev.to_status && ev.from_status !== ev.to_status && (
                <span className="inline-flex items-center gap-1 rounded bg-slate-100 px-1.5 py-0.5 text-[11px] font-medium text-slate-700">
                  {STATUS_META[ev.from_status].label}
                  <ArrowRight className="h-3 w-3" />
                  {STATUS_META[ev.to_status].label}
                </span>
              )}
            </div>

            {ev.comment && (
              <p className="mt-1 text-sm text-slate-600">{ev.comment}</p>
            )}

            <div className="mt-1 flex flex-wrap items-center gap-3 text-xs text-slate-400">
              <span className="inline-flex items-center gap-1">
                <Clock className="h-3.5 w-3.5" />
                {formatDateTime(ev.created_at)}
              </span>
              {isStaffEvent(ev) && ev.actor && (
                <span className="text-slate-500">
                  by <strong className="font-medium text-slate-700">{ev.actor.full_name}</strong>{" "}
                  ({ROLE_LABELS[ev.actor.role]})
                </span>
              )}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
