import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, MapPin, RotateCcw } from "lucide-react";
import { CivicMap } from "../components/CivicMap";
import { SlaBadge } from "../components/SlaBadge";
import { StatusBadge } from "../components/StatusBadge";
import { Timeline } from "../components/Timeline";
import { apiRequest } from "../lib/api";
import { formatDateTime } from "../lib/status";
import type { CitizenComplaintDetail } from "../types/api";

export function MyComplaintDetailPage() {
  const { identifier } = useParams();
  const [complaint, setComplaint] = useState<CitizenComplaintDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [showReopen, setShowReopen] = useState(false);
  const [reopenReason, setReopenReason] = useState("");
  const [reopening, setReopening] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const loadDetail = useCallback(async () => {
    if (!identifier) return;
    setLoading(true);
    setError(null);
    try {
      const data = await apiRequest<CitizenComplaintDetail>(
        `/complaints/mine/${encodeURIComponent(identifier)}`
      );
      setComplaint(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load complaint.");
    } finally {
      setLoading(false);
    }
  }, [identifier]);

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  const handleReopen = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!complaint) return;
    setReopening(true);
    setActionError(null);
    try {
      const updated = await apiRequest<CitizenComplaintDetail>(
        `/complaints/mine/${encodeURIComponent(complaint.tracking_code)}/reopen`,
        {
          method: "POST",
          body: JSON.stringify({ reason: reopenReason }),
        }
      );
      setComplaint(updated);
      setShowReopen(false);
      setReopenReason("");
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not reopen complaint.");
    } finally {
      setReopening(false);
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-12 text-center text-sm text-slate-500">
        Loading your complaint...
      </div>
    );
  }

  if (error || !complaint) {
    return (
      <div className="mx-auto max-w-lg px-4 py-12">
        <div className="rounded-2xl border border-rose-200 bg-white p-6 text-center">
          <p className="text-sm font-medium text-rose-700">{error ?? "Complaint not found."}</p>
          <Link to="/my/complaints" className="mt-4 inline-block text-sm font-semibold text-blue-600 hover:underline">
            ← Back to My Complaints
          </Link>
        </div>
      </div>
    );
  }

  const reportPhotos = complaint.media_items.filter((m) => m.media_kind === "REPORT_EVIDENCE");
  const resolutionPhotos = complaint.media_items.filter(
    (m) => m.media_kind === "RESOLUTION_EVIDENCE"
  );

  return (
    <div className="mx-auto max-w-5xl px-4 py-6 sm:px-6">
      <Link
        to="/my/complaints"
        className="mb-4 inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to My Complaints
      </Link>

      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="rounded-lg bg-slate-100 px-2.5 py-1 font-mono text-xs font-bold text-slate-700">
              {complaint.tracking_code}
            </span>
            <StatusBadge status={complaint.status} />
            <SlaBadge sla={complaint.sla} />
          </div>

          {complaint.status === "RESOLVED" && (
            <button
              type="button"
              onClick={() => setShowReopen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-orange-300 bg-orange-50 px-3.5 py-1.5 text-sm font-semibold text-orange-800 transition hover:bg-orange-100"
            >
              <RotateCcw className="h-4 w-4" />
              Still Not Fixed? Reopen Complaint
            </button>
          )}
        </div>

        <h1 className="mt-3 text-2xl font-bold text-slate-900">{complaint.title}</h1>
        <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-sm text-slate-600">
          <span>
            <strong>Category:</strong> {complaint.category.name}
          </span>
          <span>
            <strong>Department:</strong> {complaint.department.name}
          </span>
          <span>
            <strong>Submitted:</strong> {formatDateTime(complaint.created_at)}
          </span>
          {complaint.sla.resolution_due_at && (
            <span>
              <strong>Target Due:</strong> {formatDateTime(complaint.sla.resolution_due_at)}
            </span>
          )}
        </div>

        <p className="mt-4 whitespace-pre-line text-sm leading-relaxed text-slate-700">
          {complaint.description}
        </p>

        {complaint.resolution_notes && (
          <div className="mt-5 rounded-xl border border-emerald-200 bg-emerald-50 p-4">
            <div className="text-xs font-bold uppercase tracking-wide text-emerald-800">
              Latest Resolution Notes
            </div>
            <p className="mt-1 text-sm text-emerald-900">{complaint.resolution_notes}</p>
            {complaint.resolved_at && (
              <p className="mt-1 text-xs text-emerald-700">
                Marked resolved on {formatDateTime(complaint.resolved_at)}
              </p>
            )}
          </div>
        )}

        {complaint.rejection_reason && (
          <div className="mt-5 rounded-xl border border-rose-200 bg-rose-50 p-4">
            <div className="text-xs font-bold uppercase tracking-wide text-rose-800">
              Rejection Reason
            </div>
            <p className="mt-1 text-sm text-rose-900">{complaint.rejection_reason}</p>
          </div>
        )}
      </div>

      {/* Reopen Modal */}
      {showReopen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <h2 className="text-lg font-bold text-slate-900">Reopen Complaint</h2>
            <p className="mt-1 text-sm text-slate-600">
              Explain why the issue is still unresolved. Previous resolution notes and photos remain saved in the history.
            </p>
            {actionError && (
              <div className="mt-3 rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-700">
                {actionError}
              </div>
            )}
            <form onSubmit={handleReopen} className="mt-4 space-y-4">
              <textarea
                required
                minLength={10}
                rows={4}
                value={reopenReason}
                onChange={(e) => setReopenReason(e.target.value)}
                placeholder="Describe what is still broken or uncollected (min 10 chars)..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-orange-500"
              />
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setShowReopen(false);
                    setActionError(null);
                  }}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={reopening}
                  className="rounded-lg bg-orange-600 px-4 py-2 text-sm font-semibold text-white hover:bg-orange-700 disabled:opacity-50"
                >
                  {reopening ? "Reopening..." : "Confirm Reopen"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {(reportPhotos.length > 0 || resolutionPhotos.length > 0) && (
        <div className="mt-6 grid gap-6 md:grid-cols-2">
          {reportPhotos.length > 0 && (
            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="mb-3 text-sm font-bold text-slate-900">Your Submitted Photo</h2>
              <div className="space-y-3">
                {reportPhotos.map((m) => (
                  <img
                    key={m.id}
                    src={m.file_url}
                    alt="Issue evidence"
                    className="max-h-72 w-full rounded-xl object-cover"
                  />
                ))}
              </div>
            </section>
          )}
          {resolutionPhotos.length > 0 && (
            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="mb-3 text-sm font-bold text-emerald-800">
                Department Resolution Proof
              </h2>
              <div className="space-y-3">
                {resolutionPhotos.map((m) => (
                  <img
                    key={m.id}
                    src={m.file_url}
                    alt="Resolution proof"
                    className="max-h-72 w-full rounded-xl object-cover"
                  />
                ))}
              </div>
            </section>
          )}
        </div>
      )}

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-1 text-sm font-bold text-slate-900">Exact Reported Pin</h2>
          <p className="mb-3 inline-flex items-center gap-1 text-xs text-slate-500">
            <MapPin className="h-3.5 w-3.5" />
            {complaint.address_landmark ? `${complaint.address_landmark} · ` : ""}
            {complaint.latitude.toFixed(5)}, {complaint.longitude.toFixed(5)}
          </p>
          <CivicMap
            center={{ lat: complaint.latitude, lng: complaint.longitude }}
            zoom={15}
            selectedPoint={{ lat: complaint.latitude, lng: complaint.longitude }}
            heightClass="h-72"
          />
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-4 text-sm font-bold text-slate-900">Progress Timeline</h2>
          <Timeline events={complaint.events} />
        </section>
      </div>
    </div>
  );
}
