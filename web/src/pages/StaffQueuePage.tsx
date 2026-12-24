import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { RefreshCw, ShieldCheck } from "lucide-react";
import { SlaBadge } from "../components/SlaBadge";
import { StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import { ALL_STATUSES, formatDateTime, ROLE_LABELS, STATUS_META } from "../lib/status";
import type {
  CategoryOut,
  ComplaintStatus,
  DepartmentBrief,
  SlaEvaluationReport,
  StaffComplaintSummary,
} from "../types/api";

export function StaffQueuePage() {
  const { user } = useAuth();
  const isStaff = user?.role === "MUNICIPAL_STAFF";
  const isAdmin = user?.role === "MUNICIPAL_ADMIN";

  const [tab, setTab] = useState<"primary" | "secondary">("primary");
  const [statusFilter, setStatusFilter] = useState<ComplaintStatus | "">("");
  const [categoryId, setCategoryId] = useState("");
  const [departmentId, setDepartmentId] = useState("");

  const [categories, setCategories] = useState<CategoryOut[]>([]);
  const [departments, setDepartments] = useState<DepartmentBrief[]>([]);
  const [items, setItems] = useState<StaffComplaintSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [slaMsg, setSlaMsg] = useState<string | null>(null);
  const [scanning, setScanning] = useState(false);

  useEffect(() => {
    void Promise.all([
      apiRequest<CategoryOut[]>("/categories", { auth: false }),
      apiRequest<DepartmentBrief[]>("/public/departments", { auth: false }),
    ])
      .then(([cats, depts]) => {
        setCategories(cats);
        setDepartments(depts);
      })
      .catch(() => {});
  }, []);

  const loadQueue = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (statusFilter) params.set("status", statusFilter);
      if (categoryId) params.set("category_id", categoryId);
      if (isAdmin && departmentId) params.set("department_id", departmentId);

      let path: string;
      if (isStaff && tab === "primary") {
        path = `/staff/complaints/workload${statusFilter ? `?status=${statusFilter}` : ""}`;
      } else {
        if (!isStaff && tab === "secondary") {
          params.set("unassigned_only", "true");
        }
        const qs = params.toString();
        path = `/staff/complaints${qs ? `?${qs}` : ""}`;
      }

      const data = await apiRequest<StaffComplaintSummary[]>(path);
      setItems(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load queue.");
    } finally {
      setLoading(false);
    }
  }, [isStaff, isAdmin, tab, statusFilter, categoryId, departmentId]);

  useEffect(() => {
    void loadQueue();
  }, [loadQueue]);

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 text-blue-700">
            <ShieldCheck className="h-5 w-5" />
            <span className="text-xs font-bold uppercase tracking-wider">
              {user ? ROLE_LABELS[user.role] : ""}
              {user?.department ? ` · ${user.department.name}` : " · All Departments"}
            </span>
          </div>
          <h1 className="mt-1 text-2xl font-bold text-slate-900">
            Municipal Operations Portal
          </h1>
        </div>
        <div className="flex items-center gap-3">
          {!isStaff && (
            <button
              type="button"
              disabled={scanning}
              onClick={() => {
                setScanning(true);
                setSlaMsg(null);
                void apiRequest<SlaEvaluationReport>("/sla/evaluate", { method: "POST" })
                  .then((rep) => {
                    setSlaMsg(
                      `SLA scan done: checked ${rep.evaluated_count}, warnings ${rep.approaching_flagged}, L1 ${rep.level1_escalations}, L2 ${rep.level2_escalations}.`
                    );
                    return loadQueue();
                  })
                  .catch((err) =>
                    setError(err instanceof Error ? err.message : "SLA scan failed.")
                  )
                  .finally(() => setScanning(false));
              }}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${scanning ? "animate-spin" : ""}`} />
              Run SLA Check
            </button>
          )}
          <span className="text-sm font-medium text-slate-500">
            {items.length} {items.length === 1 ? "complaint" : "complaints"}
          </span>
        </div>
      </div>

      {slaMsg && (
        <div className="mb-4 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800">
          {slaMsg}
        </div>
      )}

      {/* Tabs + Filters */}
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setTab("primary")}
            className={`rounded-lg px-3.5 py-1.5 text-sm font-semibold transition ${
              tab === "primary"
                ? "bg-blue-600 text-white"
                : "bg-slate-100 text-slate-700 hover:bg-slate-200"
            }`}
          >
            {isStaff ? "My Assigned Workload" : "All Queue"}
          </button>
          <button
            type="button"
            onClick={() => setTab("secondary")}
            className={`rounded-lg px-3.5 py-1.5 text-sm font-semibold transition ${
              tab === "secondary"
                ? "bg-blue-600 text-white"
                : "bg-slate-100 text-slate-700 hover:bg-slate-200"
            }`}
          >
            {isStaff ? "All Department Complaints" : "Unassigned Only"}
          </button>
        </div>

        <div className="flex flex-wrap gap-2">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as ComplaintStatus | "")}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm outline-none focus:border-blue-500"
          >
            <option value="">All Statuses</option>
            {ALL_STATUSES.map((st) => (
              <option key={st} value={st}>
                {STATUS_META[st].label}
              </option>
            ))}
          </select>

          <select
            value={categoryId}
            onChange={(e) => setCategoryId(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm outline-none focus:border-blue-500"
          >
            <option value="">All Categories</option>
            {categories.map((cat) => (
              <option key={cat.id} value={cat.id}>
                {cat.name}
              </option>
            ))}
          </select>

          {isAdmin && (
            <select
              value={departmentId}
              onChange={(e) => setDepartmentId(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm outline-none focus:border-blue-500"
            >
              <option value="">All Departments</option>
              {departments.map((dept) => (
                <option key={dept.id} value={dept.id}>
                  {dept.name}
                </option>
              ))}
            </select>
          )}
        </div>
      </div>

      {error && (
        <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="py-12 text-center text-sm text-slate-500">Loading department queue...</div>
      ) : items.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center text-sm text-slate-500">
          No complaints in this view yet.
        </div>
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-4 py-3">Tracking ID</th>
                  <th className="px-4 py-3">Issue</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">SLA</th>
                  <th className="px-4 py-3">Assigned Staff</th>
                  <th className="px-4 py-3">Submitted</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50/70">
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-xs font-bold text-slate-600">
                      {item.tracking_code}
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-900">{item.title}</div>
                      <div className="text-xs text-slate-500">
                        {item.category.name} · {item.department.code}
                      </div>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <StatusBadge status={item.status} />
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <SlaBadge sla={item.sla} />
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      {item.assigned_staff ? (
                        <span className="text-sm text-slate-800">
                          {item.assigned_staff.full_name}
                        </span>
                      ) : (
                        <span className="rounded-full bg-amber-50 px-2 py-0.5 text-xs font-semibold text-amber-800">
                          Unassigned
                        </span>
                      )}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-500">
                      {formatDateTime(item.created_at)}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-right">
                      <Link
                        to={`/portal/complaints/${item.tracking_code}`}
                        className="font-semibold text-blue-600 hover:underline"
                      >
                        Manage →
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
