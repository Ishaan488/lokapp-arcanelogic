import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { MapPin, PlusCircle } from "lucide-react";
import { SlaBadge } from "../components/SlaBadge";
import { StatusBadge } from "../components/StatusBadge";
import { apiRequest } from "../lib/api";
import { ALL_STATUSES, formatDateTime, STATUS_META } from "../lib/status";
import type { CitizenComplaintSummary, ComplaintStatus } from "../types/api";

export function MyComplaintsPage() {
  const [items, setItems] = useState<CitizenComplaintSummary[]>([]);
  const [statusFilter, setStatusFilter] = useState<ComplaintStatus | "">("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    setError(null);
    const qs = statusFilter ? `?status=${statusFilter}` : "";
    apiRequest<CitizenComplaintSummary[]>(`/complaints/mine${qs}`)
      .then(setItems)
      .catch((err) =>
        setError(err instanceof Error ? err.message : "Failed to load your complaints.")
      )
      .finally(() => setLoading(false));
  }, [statusFilter]);

  return (
    <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">My Submitted Complaints</h1>
          <p className="mt-1 text-sm text-slate-600">
            Track status updates, view resolution evidence, or reopen an unresolved issue.
          </p>
        </div>
        <Link
          to="/report"
          className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-blue-700"
        >
          <PlusCircle className="h-4 w-4" />
          Report New Issue
        </Link>
      </div>

      {/* Status Filter Pills */}
      <div className="mb-5 flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => setStatusFilter("")}
          className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
            statusFilter === ""
              ? "bg-slate-900 text-white"
              : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
          }`}
        >
          All
        </button>
        {ALL_STATUSES.map((st) => (
          <button
            key={st}
            type="button"
            onClick={() => setStatusFilter(st)}
            className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
              statusFilter === st
                ? "bg-blue-600 text-white"
                : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
            }`}
          >
            {STATUS_META[st].label}
          </button>
        ))}
      </div>

      {error && (
        <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="py-12 text-center text-sm text-slate-500">Loading your complaints...</div>
      ) : items.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center">
          <MapPin className="mx-auto h-8 w-8 text-slate-400" />
          <h2 className="mt-2 text-base font-semibold text-slate-800">No complaints found</h2>
          <p className="mt-1 text-sm text-slate-500">
            Submit your first civic issue report to start tracking its resolution.
          </p>
          <Link
            to="/report"
            className="mt-4 inline-block rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700"
          >
            Report an Issue
          </Link>
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <Link
              key={item.id}
              to={`/my/complaints/${item.tracking_code}`}
              className="flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm transition hover:border-blue-300 hover:shadow-md sm:flex-row sm:items-center sm:justify-between"
            >
              <div className="flex items-start gap-4">
                {item.thumbnail_url ? (
                  <img
                    src={item.thumbnail_url}
                    alt={item.title}
                    className="h-16 w-20 shrink-0 rounded-lg object-cover"
                  />
                ) : (
                  <div className="flex h-16 w-20 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-[10px] font-medium text-slate-400">
                    No photo
                  </div>
                )}
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold text-slate-500">
                      {item.tracking_code}
                    </span>
                    <StatusBadge status={item.status} />
                    <SlaBadge sla={item.sla} />
                  </div>
                  <h3 className="mt-1 text-base font-semibold text-slate-900">{item.title}</h3>
                  <p className="mt-0.5 text-xs text-slate-500">
                    {item.category.name} · {item.department.name}
                    {item.address_landmark ? ` · ${item.address_landmark}` : ""}
                  </p>
                </div>
              </div>
              <div className="text-xs text-slate-400 sm:text-right">
                <div>Submitted {formatDateTime(item.created_at)}</div>
                <div className="mt-1 font-semibold text-blue-600">View Timeline →</div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
