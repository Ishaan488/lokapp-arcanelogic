import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, CheckCircle2, Mail, MapPin, Phone, UserCheck, XCircle } from "lucide-react";
import { CivicMap } from "../components/CivicMap";
import { SlaBadge } from "../components/SlaBadge";
import { StatusBadge } from "../components/StatusBadge";
import { Timeline } from "../components/Timeline";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import { formatDateTime } from "../lib/status";
import type { StaffComplaintDetail, StaffMember } from "../types/api";

export function StaffComplaintDetailPage() {
  const { identifier } = useParams();
  const { user } = useAuth();
  const isSupervisorOrAdmin =
    user?.role === "DEPARTMENT_SUPERVISOR" || user?.role === "MUNICIPAL_ADMIN";

  const [complaint, setComplaint] = useState<StaffComplaintDetail | null>(null);
  const [staffOptions, setStaffOptions] = useState<StaffMember[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [actionErr, setActionErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Form states
  const [selectedStaffId, setSelectedStaffId] = useState("");
  const [assignNote, setAssignNote] = useState("");
  const [statusComment, setStatusComment] = useState("");
  const [resolutionNotes, setResolutionNotes] = useState("");
  const [evidencePhoto, setEvidencePhoto] = useState<File | null>(null);
  const [showRejectModal, setShowRejectModal] = useState(false);
  const [rejectReason, setRejectReason] = useState("");

  const loadData = useCallback(async () => {
    if (!identifier) return;
    setLoading(true);
    setError(null);
    try {
      const detail = await apiRequest<StaffComplaintDetail>(
        `/staff/complaints/${encodeURIComponent(identifier)}`
      );
      setComplaint(detail);

      if (isSupervisorOrAdmin) {
        const staffList = await apiRequest<StaffMember[]>(
          `/users/department-staff?department_id=${detail.department.id}`
        );
        setStaffOptions(staffList);
        if (staffList.length > 0 && !selectedStaffId) {
          const fallback =
            staffList.find((m) => m.id !== detail.assigned_staff?.id) ?? staffList[0];
          setSelectedStaffId(fallback.id);
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load complaint.");
    } finally {
      setLoading(false);
    }
  }, [identifier, isSupervisorOrAdmin]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const runAction = async (fn: () => Promise<StaffComplaintDetail>, successText: string) => {
    setBusy(true);
    setActionErr(null);
    setActionMsg(null);
    try {
      const updated = await fn();
      setComplaint(updated);
      setActionMsg(successText);
    } catch (err) {
      setActionErr(err instanceof Error ? err.message : "Action failed.");
    } finally {
      setBusy(false);
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-12 text-center text-sm text-slate-500">
        Loading operational complaint record...
      </div>
    );
  }

  if (error || !complaint) {
    return (
      <div className="mx-auto max-w-lg px-4 py-12">
        <div className="rounded-2xl border border-rose-200 bg-white p-6 text-center">
          <p className="text-sm font-medium text-rose-700">{error ?? "Complaint not found."}</p>
          <Link to="/portal" className="mt-4 inline-block text-sm font-semibold text-blue-600 hover:underline">
            ← Back to Department Portal
          </Link>
        </div>
      </div>
    );
  }

  const isTerminal = complaint.status === "RESOLVED" || complaint.status === "REJECTED";
  const isAssignedToMe = complaint.assigned_staff?.id === user?.id;
  const canStartReview =
    complaint.status === "SUBMITTED" || complaint.status === "REOPENED";
  const canStartProgress =
    (complaint.status === "UNDER_REVIEW" ||
      complaint.status === "ASSIGNED" ||
      complaint.status === "REOPENED") &&
    (isSupervisorOrAdmin || isAssignedToMe);
  const canResolve =
    complaint.status === "IN_PROGRESS" && (isSupervisorOrAdmin || isAssignedToMe);

  return (
    <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
      <Link
        to="/portal"
        className="mb-4 inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to Department Portal
      </Link>

      {actionMsg && (
        <div className="mb-4 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-800">
          {actionMsg}
        </div>
      )}
      {actionErr && (
        <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm font-medium text-rose-700">
          {actionErr}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Main Column */}
        <div className="space-y-6 lg:col-span-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-lg bg-slate-100 px-2.5 py-1 font-mono text-xs font-bold text-slate-700">
                  {complaint.tracking_code}
                </span>
                <StatusBadge status={complaint.status} />
                <SlaBadge sla={complaint.sla} />
              </div>
              <span className="text-xs text-slate-500">
                {formatDateTime(complaint.created_at)}
              </span>
            </div>

            <h1 className="mt-3 text-2xl font-bold text-slate-900">{complaint.title}</h1>
            <p className="mt-1 text-sm text-slate-600">
              {complaint.category.name} · {complaint.department.name}
            </p>
            <p className="mt-4 whitespace-pre-line text-sm leading-relaxed text-slate-700">
              {complaint.description}
            </p>

            {complaint.resolution_notes && (
              <div className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900">
                <div className="text-xs font-bold uppercase text-emerald-800">
                  Resolution Notes
                </div>
                <p className="mt-1">{complaint.resolution_notes}</p>
              </div>
            )}

            {complaint.rejection_reason && (
              <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">
                <div className="text-xs font-bold uppercase text-rose-800">
                  Rejection Reason
                </div>
                <p className="mt-1">{complaint.rejection_reason}</p>
              </div>
            )}
          </div>

          {/* Evidence Gallery */}
          {complaint.media_items.length > 0 && (
            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="mb-3 text-sm font-bold text-slate-900">Attached Evidence</h2>
              <div className="grid gap-4 sm:grid-cols-2">
                {complaint.media_items.map((m) => (
                  <div key={m.id}>
                    <div className="mb-1 text-xs font-semibold text-slate-500">
                      {m.media_kind === "REPORT_EVIDENCE"
                        ? "Citizen Report Photo"
                        : "Resolution Proof Photo"}
                    </div>
                    <img
                      src={m.file_url}
                      alt={m.media_kind}
                      className="h-52 w-full rounded-xl object-cover"
                    />
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* Exact Location Map */}
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-1 text-sm font-bold text-slate-900">Exact Reported Coordinates</h2>
            <p className="mb-3 inline-flex items-center gap-1 text-xs text-slate-500">
              <MapPin className="h-3.5 w-3.5" />
              {complaint.address_landmark ? `${complaint.address_landmark} · ` : ""}
              {complaint.latitude.toFixed(6)}, {complaint.longitude.toFixed(6)}
            </p>
            <CivicMap
              center={{ lat: complaint.latitude, lng: complaint.longitude }}
              zoom={15}
              selectedPoint={{ lat: complaint.latitude, lng: complaint.longitude }}
              heightClass="h-64"
            />
          </section>

          {/* Audit Timeline */}
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-4 text-sm font-bold text-slate-900">
              Full Audit Timeline (with Acting Users)
            </h2>
            <Timeline events={complaint.events} />
          </section>
        </div>

        {/* Action Sidebar */}
        <div className="space-y-5">
          {/* SLA Deadlines & Escalations */}
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-500">
              SLA Tracking
            </h2>
            <div className="mb-2">
              <SlaBadge sla={complaint.sla} />
            </div>
            <dl className="space-y-1 text-xs text-slate-600">
              {complaint.sla.response_due_at && (
                <div className="flex justify-between">
                  <dt>Response Due:</dt>
                  <dd className="font-medium text-slate-800">
                    {formatDateTime(complaint.sla.response_due_at)}
                  </dd>
                </div>
              )}
              {complaint.sla.resolution_due_at && (
                <div className="flex justify-between">
                  <dt>Resolution Due:</dt>
                  <dd className="font-medium text-slate-800">
                    {formatDateTime(complaint.sla.resolution_due_at)}
                  </dd>
                </div>
              )}
              {complaint.sla.first_responded_at && (
                <div className="flex justify-between">
                  <dt>First Response:</dt>
                  <dd className="font-medium text-slate-800">
                    {formatDateTime(complaint.sla.first_responded_at)}
                  </dd>
                </div>
              )}
            </dl>
            {complaint.escalations.length > 0 && (
              <div className="mt-3 border-t border-slate-100 pt-3">
                <div className="mb-1.5 text-[11px] font-bold text-rose-700">
                  Escalation History ({complaint.escalations.length})
                </div>
                <ul className="space-y-1.5 text-[11px] text-slate-600">
                  {complaint.escalations.map((esc) => (
                    <li key={esc.id} className="rounded bg-rose-50 p-2 text-rose-900">
                      <div className="font-semibold">
                        Level {esc.from_level} → Level {esc.to_level} ({esc.escalated_to_role})
                      </div>
                      <div>{esc.reason}</div>
                      <div className="text-[10px] text-rose-600">
                        {formatDateTime(esc.created_at)}
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </section>

          {/* Reporter Card */}
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-500">
              Citizen Reporter (Internal Only)
            </h2>
            <div className="text-sm font-semibold text-slate-900">
              {complaint.reporter.full_name}
            </div>
            <div className="mt-1 inline-flex items-center gap-1.5 text-xs text-slate-600">
              <Mail className="h-3.5 w-3.5" />
              {complaint.reporter.email}
            </div>
            {complaint.reporter.phone && (
              <div className="mt-1 flex items-center gap-1.5 text-xs text-slate-600">
                <Phone className="h-3.5 w-3.5" />
                {complaint.reporter.phone}
              </div>
            )}
          </section>

          {/* Assignment Panel */}
          {isSupervisorOrAdmin && !isTerminal && (
            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="mb-3 inline-flex items-center gap-1.5 text-sm font-bold text-slate-900">
                <UserCheck className="h-4 w-4 text-indigo-600" />
                {complaint.assigned_staff ? "Reassign Staff" : "Assign Staff"}
              </h2>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void runAction(
                    () =>
                      apiRequest<StaffComplaintDetail>(
                        `/staff/complaints/${encodeURIComponent(complaint.tracking_code)}/assign`,
                        {
                          method: "POST",
                          body: JSON.stringify({
                            staff_id: selectedStaffId,
                            note: assignNote.trim() || undefined,
                          }),
                        }
                      ),
                    "Complaint assignment updated."
                  ).then(() => setAssignNote(""));
                }}
                className="space-y-3"
              >
                <select
                  required
                  value={selectedStaffId}
                  onChange={(e) => setSelectedStaffId(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                >
                  {staffOptions.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.full_name}
                    </option>
                  ))}
                </select>
                <input
                  type="text"
                  value={assignNote}
                  onChange={(e) => setAssignNote(e.target.value)}
                  placeholder="Assignment note (optional)"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <button
                  type="submit"
                  disabled={busy || !selectedStaffId}
                  className="w-full rounded-lg bg-indigo-600 px-3 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                >
                  Save Assignment
                </button>
              </form>
            </section>
          )}

          {/* Lifecycle Actions */}
          {!isTerminal && (
            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="mb-3 text-sm font-bold text-slate-900">Workflow Actions</h2>

              {(canStartReview || canStartProgress) && (
                <div className="space-y-2.5">
                  <input
                    type="text"
                    value={statusComment}
                    onChange={(e) => setStatusComment(e.target.value)}
                    placeholder="Status update note (optional)"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  {canStartReview && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() =>
                        void runAction(
                          () =>
                            apiRequest<StaffComplaintDetail>(
                              `/staff/complaints/${encodeURIComponent(complaint.tracking_code)}/status`,
                              {
                                method: "POST",
                                body: JSON.stringify({
                                  to_status: "UNDER_REVIEW",
                                  comment: statusComment.trim() || undefined,
                                }),
                              }
                            ),
                          "Complaint moved to Under Review."
                        ).then(() => setStatusComment(""))
                      }
                      className="w-full rounded-lg bg-sky-600 px-3 py-2 text-sm font-semibold text-white hover:bg-sky-700 disabled:opacity-50"
                    >
                      Mark Under Review
                    </button>
                  )}
                  {canStartProgress && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() =>
                        void runAction(
                          () =>
                            apiRequest<StaffComplaintDetail>(
                              `/staff/complaints/${encodeURIComponent(complaint.tracking_code)}/status`,
                              {
                                method: "POST",
                                body: JSON.stringify({
                                  to_status: "IN_PROGRESS",
                                  comment: statusComment.trim() || undefined,
                                }),
                              }
                            ),
                          "Work started (In Progress)."
                        ).then(() => setStatusComment(""))
                      }
                      className="w-full rounded-lg bg-amber-600 px-3 py-2 text-sm font-semibold text-white hover:bg-amber-700 disabled:opacity-50"
                    >
                      Start Work (In Progress)
                    </button>
                  )}
                </div>
              )}

              {/* Resolve Form */}
              {canResolve && (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const fd = new FormData();
                    fd.append("resolution_notes", resolutionNotes);
                    if (evidencePhoto) fd.append("evidence_photo", evidencePhoto);
                    void runAction(
                      () =>
                        apiRequest<StaffComplaintDetail>(
                          `/staff/complaints/${encodeURIComponent(complaint.tracking_code)}/resolve`,
                          { method: "POST", body: fd }
                        ),
                      "Complaint resolved successfully!"
                    ).then(() => {
                      setResolutionNotes("");
                      setEvidencePhoto(null);
                    });
                  }}
                  className="mt-4 space-y-3 border-t border-slate-100 pt-4"
                >
                  <div className="inline-flex items-center gap-1.5 text-xs font-bold uppercase text-emerald-800">
                    <CheckCircle2 className="h-4 w-4" />
                    Submit Resolution
                  </div>
                  <textarea
                    required
                    minLength={10}
                    rows={3}
                    value={resolutionNotes}
                    onChange={(e) => setResolutionNotes(e.target.value)}
                    placeholder="Describe completed repair work (min 10 chars)..."
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <input
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    onChange={(e) => setEvidencePhoto(e.target.files?.[0] ?? null)}
                    className="block w-full text-xs text-slate-600 file:mr-2 file:rounded-lg file:border-0 file:bg-emerald-50 file:px-3 file:py-1.5 file:font-semibold file:text-emerald-700 hover:file:bg-emerald-100"
                  />
                  <button
                    type="submit"
                    disabled={busy}
                    className="w-full rounded-lg bg-emerald-600 px-3 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                  >
                    Mark Resolved
                  </button>
                </form>
              )}

              {/* Reject Button */}
              {isSupervisorOrAdmin && (
                <button
                  type="button"
                  onClick={() => setShowRejectModal(true)}
                  className="mt-4 inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-rose-300 bg-rose-50 px-3 py-2 text-sm font-semibold text-rose-700 hover:bg-rose-100"
                >
                  <XCircle className="h-4 w-4" />
                  Reject Complaint
                </button>
              )}
            </section>
          )}

          {/* Assignment History */}
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-3 text-sm font-bold text-slate-900">Assignment History</h2>
            {complaint.assignments.length === 0 ? (
              <p className="text-xs text-slate-500">Not assigned to any staff member yet.</p>
            ) : (
              <ul className="space-y-2.5 text-xs">
                {complaint.assignments.map((a) => (
                  <li key={a.id} className="rounded-lg bg-slate-50 p-2.5">
                    <div className="font-semibold text-slate-800">{a.assigned_to.full_name}</div>
                    <div className="text-slate-500">
                      by {a.assigned_by.full_name} · {formatDateTime(a.created_at)}
                    </div>
                    {a.note && <div className="mt-1 text-slate-600">{a.note}</div>}
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      </div>

      {/* Reject Modal */}
      {showRejectModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <h2 className="text-lg font-bold text-slate-900">Reject Complaint</h2>
            <p className="mt-1 text-sm text-slate-600">
              A clear explanation is required (BR-09) and will be shown to the citizen and public timeline.
            </p>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void runAction(
                  () =>
                    apiRequest<StaffComplaintDetail>(
                      `/staff/complaints/${encodeURIComponent(complaint.tracking_code)}/reject`,
                      {
                        method: "POST",
                        body: JSON.stringify({ reason: rejectReason }),
                      }
                    ),
                  "Complaint rejected."
                ).then(() => {
                  setShowRejectModal(false);
                  setRejectReason("");
                });
              }}
              className="mt-4 space-y-4"
            >
              <textarea
                required
                minLength={10}
                rows={4}
                value={rejectReason}
                onChange={(e) => setRejectReason(e.target.value)}
                placeholder="Explain why this report is rejected (min 10 characters)..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-rose-500"
              />
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowRejectModal(false)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={busy}
                  className="rounded-lg bg-rose-600 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-700 disabled:opacity-50"
                >
                  Confirm Rejection
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
