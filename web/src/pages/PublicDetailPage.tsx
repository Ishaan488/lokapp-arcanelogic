import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Clock, MapPin, ShieldCheck } from "lucide-react";
import { CivicMap } from "../components/CivicMap";
import { SlaBadge } from "../components/SlaBadge";
import { StatusBadge } from "../components/StatusBadge";
import { Timeline } from "../components/Timeline";
import { apiRequest } from "../lib/api";
import { formatDateTime, formatElapsed } from "../lib/status";
import type { PublicComplaintDetail } from "../types/api";

export function PublicDetailPage() {
  const { identifier } = useParams();
  const [complaint, setComplaint] = useState<PublicComplaintDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!identifier) return;
    setLoading(true);
    setError(null);
    apiRequest<PublicComplaintDetail>(`/public/complaints/${encodeURIComponent(identifier)}`, {
      auth: false,
    })
      .then(setComplaint)
      .catch((err) =>
        setError(err instanceof Error ? err.message : "Could not load complaint.")
      )
      .finally(() => setLoading(false));
  }, [identifier]);

  if (loading) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-12 text-center text-sm text-slate-500">
        Loading complaint details...
      </div>
    );
  }

  if (error || !complaint) {
    return (
      <div className="mx-auto max-w-lg px-4 py-12">
        <div className="rounded-2xl border border-rose-200 bg-white p-6 text-center">
          <p className="text-sm font-medium text-rose-700">{error ?? "Complaint not found."}</p>
          <Link to="/" className="mt-4 inline-block text-sm font-semibold text-blue-600 hover:underline">
            ← Back to Public Feed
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
        to="/"
        className="mb-4 inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to Public Feed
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
          <span className="inline-flex items-center gap-1 text-xs font-medium text-slate-600">
            <Clock className="h-4 w-4 text-slate-400" />
            {formatElapsed(complaint.elapsed_hours, complaint.status)}
          </span>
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
            <strong>Reported:</strong> {formatDateTime(complaint.created_at)}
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
              Resolution Summary
            </div>
            <p className="mt-1 text-sm text-emerald-900">{complaint.resolution_notes}</p>
            {complaint.resolved_at && (
              <p className="mt-1 text-xs text-emerald-700">
                Resolved on {formatDateTime(complaint.resolved_at)}
              </p>
            )}
          </div>
        )}

        {complaint.rejection_reason && (
          <div className="mt-5 rounded-xl border border-rose-200 bg-rose-50 p-4">
            <div className="text-xs font-bold uppercase tracking-wide text-rose-800">
              Rejection Explanation
            </div>
            <p className="mt-1 text-sm text-rose-900">{complaint.rejection_reason}</p>
          </div>
        )}

        <div className="mt-5 inline-flex items-center gap-2 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600">
          <ShieldCheck className="h-4 w-4 text-emerald-600" />
          Privacy protected: citizen &amp; staff identities are hidden and GPS pins are rounded to ~110m.
        </div>
      </div>

      {/* Photos */}
      {(reportPhotos.length > 0 || resolutionPhotos.length > 0) && (
        <div className="mt-6 grid gap-6 md:grid-cols-2">
          {reportPhotos.length > 0 && (
            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="mb-3 text-sm font-bold text-slate-900">Reported Issue Evidence</h2>
              <div className="space-y-3">
                {reportPhotos.map((m) => (
                  <img
                    key={m.id}
                    src={m.file_url}
                    alt="Reported issue"
                    className="max-h-72 w-full rounded-xl object-cover"
                  />
                ))}
              </div>
            </section>
          )}
          {resolutionPhotos.length > 0 && (
            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="mb-3 text-sm font-bold text-emerald-800">
                Resolution Proof Photo
              </h2>
              <div className="space-y-3">
                {resolutionPhotos.map((m) => (
                  <img
                    key={m.id}
                    src={m.file_url}
                    alt="Resolution evidence"
                    className="max-h-72 w-full rounded-xl object-cover"
                  />
                ))}
              </div>
            </section>
          )}
        </div>
      )}

      {/* Map + Timeline */}
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-1 text-sm font-bold text-slate-900">Approximate Location</h2>
          <p className="mb-3 inline-flex items-center gap-1 text-xs text-slate-500">
            <MapPin className="h-3.5 w-3.5" />
            {complaint.address_landmark ? `${complaint.address_landmark} · ` : ""}
            {complaint.latitude}, {complaint.longitude}
          </p>
          <CivicMap
            center={{ lat: complaint.latitude, lng: complaint.longitude }}
            zoom={14}
            markers={[
              {
                id: complaint.id,
                trackingCode: complaint.tracking_code,
                title: complaint.title,
                status: complaint.status,
                categoryName: complaint.category.name,
                lat: complaint.latitude,
                lng: complaint.longitude,
              },
            ]}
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
