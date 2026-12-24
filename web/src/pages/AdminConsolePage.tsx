import { useCallback, useEffect, useState } from "react";
import { Plus, RefreshCw, Settings } from "lucide-react";
import { apiRequest } from "../lib/api";
import { formatDateTime, ROLE_LABELS } from "../lib/status";
import type {
  AdminAuditLogEntry,
  AdminCategory,
  AdminDepartment,
  AdminSlaRule,
  AdminUser,
  SlaEvaluationReport,
  UserRole,
} from "../types/api";

type AdminTab = "departments" | "categories" | "users" | "sla" | "audit";

const ALL_ROLES: UserRole[] = [
  "CITIZEN",
  "MUNICIPAL_STAFF",
  "DEPARTMENT_SUPERVISOR",
  "MUNICIPAL_ADMIN",
  "HIGHER_OFFICIAL",
];

export function AdminConsolePage() {
  const [tab, setTab] = useState<AdminTab>("departments");
  const [departments, setDepartments] = useState<AdminDepartment[]>([]);
  const [categories, setCategories] = useState<AdminCategory[]>([]);
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [slaRules, setSlaRules] = useState<AdminSlaRule[]>([]);
  const [auditLogs, setAuditLogs] = useState<AdminAuditLogEntry[]>([]);

  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Create Department form
  const [deptCode, setDeptCode] = useState("");
  const [deptName, setDeptName] = useState("");
  const [deptDesc, setDeptDesc] = useState("");

  // Create Category form
  const [catSlug, setCatSlug] = useState("");
  const [catName, setCatName] = useState("");
  const [catDeptId, setCatDeptId] = useState("");

  // Create User form
  const [roleFilter, setRoleFilter] = useState<UserRole | "">("");
  const [userName, setUserName] = useState("");
  const [userEmail, setUserEmail] = useState("");
  const [userPhone, setUserPhone] = useState("");
  const [userPassword, setUserPassword] = useState("");
  const [userRole, setUserRole] = useState<UserRole>("MUNICIPAL_STAFF");
  const [userDeptId, setUserDeptId] = useState("");

  // Create SLA Rule form
  const [ruleName, setRuleName] = useState("");
  const [ruleScope, setRuleScope] = useState<"global" | "category" | "department">("category");
  const [ruleCatId, setRuleCatId] = useState("");
  const [ruleDeptId, setRuleDeptId] = useState("");
  const [ruleRespHrs, setRuleRespHrs] = useState(6);
  const [ruleResHrs, setRuleResHrs] = useState(24);
  const [ruleWarnPct, setRuleWarnPct] = useState(75);
  const [ruleL2Hrs, setRuleL2Hrs] = useState(24);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [depts, cats, usrs, rules, logs] = await Promise.all([
        apiRequest<AdminDepartment[]>("/admin/departments"),
        apiRequest<AdminCategory[]>("/admin/categories"),
        apiRequest<AdminUser[]>("/admin/users"),
        apiRequest<AdminSlaRule[]>("/admin/sla-rules"),
        apiRequest<AdminAuditLogEntry[]>("/admin/audit-logs?limit=100"),
      ]);
      setDepartments(depts);
      setCategories(cats);
      setUsers(usrs);
      setSlaRules(rules);
      setAuditLogs(logs);
      if (depts.length > 0 && !catDeptId) setCatDeptId(depts[0].id);
      if (depts.length > 0 && !userDeptId) setUserDeptId(depts[0].id);
      if (depts.length > 0 && !ruleDeptId) setRuleDeptId(depts[0].id);
      if (cats.length > 0 && !ruleCatId) setRuleCatId(cats[0].id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load admin data.");
    } finally {
      setLoading(false);
    }
  }, [catDeptId, userDeptId, ruleDeptId, ruleCatId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const notify = (msg: string) => {
    setError(null);
    setMessage(msg);
  };

  const fail = (err: unknown) => {
    setMessage(null);
    setError(err instanceof Error ? err.message : "Operation failed.");
  };

  const filteredUsers = roleFilter ? users.filter((u) => u.role === roleFilter) : users;
  const activeDepartments = departments.filter((d) => d.is_active);
  const requiresDept = userRole === "MUNICIPAL_STAFF" || userRole === "DEPARTMENT_SUPERVISOR";

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 text-blue-700">
            <Settings className="h-5 w-5" />
            <span className="text-xs font-bold uppercase tracking-wider">
              Municipal Administration
            </span>
          </div>
          <h1 className="mt-1 text-2xl font-bold text-slate-900">Admin Operations Console</h1>
          <p className="mt-1 text-sm text-slate-600">
            Manage departments, category routing, staff accounts, SLA escalation policies, and audit logs.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadAll()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {message && (
        <div className="mb-4 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-800">
          {message}
        </div>
      )}
      {error && (
        <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm font-medium text-rose-700">
          {error}
        </div>
      )}

      {/* Tabs */}
      <div className="mb-6 flex flex-wrap gap-2 rounded-2xl border border-slate-200 bg-white p-2 shadow-sm">
        {(
          [
            ["departments", `Departments (${departments.length})`],
            ["categories", `Categories & Routing (${categories.length})`],
            ["users", `Staff & Accounts (${users.length})`],
            ["sla", `SLA Rules (${slaRules.length})`],
            ["audit", `Audit Logs (${auditLogs.length})`],
          ] as [AdminTab, string][]
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setTab(key)}
            className={`rounded-xl px-4 py-2 text-sm font-semibold transition ${
              tab === key
                ? "bg-blue-600 text-white"
                : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {/* Tab 1: Departments */}
      {tab === "departments" && (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm lg:col-span-2">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Code</th>
                  <th className="px-4 py-3">Department</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {departments.map((d) => (
                  <tr key={d.id}>
                    <td className="px-4 py-3 font-mono text-xs font-bold text-slate-700">{d.code}</td>
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-900">{d.name}</div>
                      {d.description && (
                        <div className="text-xs text-slate-500">{d.description}</div>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full px-2 py-0.5 text-xs font-semibold ${
                          d.is_active
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-slate-100 text-slate-500"
                        }`}
                      >
                        {d.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => {
                          void apiRequest(`/admin/departments/${d.id}`, {
                            method: "PATCH",
                            body: JSON.stringify({ is_active: !d.is_active }),
                          })
                            .then(() => {
                              notify(`Department ${d.code} updated.`);
                              return loadAll();
                            })
                            .catch(fail);
                        }}
                        className="text-xs font-semibold text-blue-600 hover:underline"
                      >
                        {d.is_active ? "Deactivate" : "Activate"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              void apiRequest("/admin/departments", {
                method: "POST",
                body: JSON.stringify({
                  code: deptCode,
                  name: deptName,
                  description: deptDesc.trim() || undefined,
                }),
              })
                .then(() => {
                  setDeptCode("");
                  setDeptName("");
                  setDeptDesc("");
                  notify("Department created.");
                  return loadAll();
                })
                .catch(fail);
            }}
            className="h-fit space-y-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
          >
            <h2 className="inline-flex items-center gap-1.5 text-sm font-bold text-slate-900">
              <Plus className="h-4 w-4" /> Create Department
            </h2>
            <input
              required
              value={deptCode}
              onChange={(e) => setDeptCode(e.target.value)}
              placeholder="Code (e.g. WATER)"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              value={deptName}
              onChange={(e) => setDeptName(e.target.value)}
              placeholder="Department Name"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <textarea
              rows={2}
              value={deptDesc}
              onChange={(e) => setDeptDesc(e.target.value)}
              placeholder="Description (optional)"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <button
              type="submit"
              className="w-full rounded-lg bg-blue-600 px-3 py-2 text-sm font-semibold text-white hover:bg-blue-700"
            >
              Add Department
            </button>
          </form>
        </div>
      )}

      {/* Tab 2: Categories & Routing */}
      {tab === "categories" && (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm lg:col-span-2">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Routed Department</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {categories.map((c) => (
                  <tr key={c.id}>
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-900">{c.name}</div>
                      <div className="font-mono text-xs text-slate-500">{c.slug}</div>
                    </td>
                    <td className="px-4 py-3">
                      <select
                        value={c.default_department.id}
                        onChange={(e) => {
                          void apiRequest(`/admin/categories/${c.id}`, {
                            method: "PATCH",
                            body: JSON.stringify({ default_department_id: e.target.value }),
                          })
                            .then(() => {
                              notify(`Routing updated for '${c.name}'.`);
                              return loadAll();
                            })
                            .catch(fail);
                        }}
                        className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs"
                      >
                        {activeDepartments.map((d) => (
                          <option key={d.id} value={d.id}>
                            {d.code} — {d.name}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full px-2 py-0.5 text-xs font-semibold ${
                          c.is_active
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-slate-100 text-slate-500"
                        }`}
                      >
                        {c.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => {
                          void apiRequest(`/admin/categories/${c.id}`, {
                            method: "PATCH",
                            body: JSON.stringify({ is_active: !c.is_active }),
                          })
                            .then(() => {
                              notify(`Category '${c.name}' updated.`);
                              return loadAll();
                            })
                            .catch(fail);
                        }}
                        className="text-xs font-semibold text-blue-600 hover:underline"
                      >
                        {c.is_active ? "Deactivate" : "Activate"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              void apiRequest("/admin/categories", {
                method: "POST",
                body: JSON.stringify({
                  slug: catSlug,
                  name: catName,
                  default_department_id: catDeptId,
                }),
              })
                .then(() => {
                  setCatSlug("");
                  setCatName("");
                  notify("Category created and mapped.");
                  return loadAll();
                })
                .catch(fail);
            }}
            className="h-fit space-y-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
          >
            <h2 className="inline-flex items-center gap-1.5 text-sm font-bold text-slate-900">
              <Plus className="h-4 w-4" /> Create Category
            </h2>
            <input
              required
              value={catSlug}
              onChange={(e) => setCatSlug(e.target.value)}
              placeholder="Slug (e.g. water-leak)"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              value={catName}
              onChange={(e) => setCatName(e.target.value)}
              placeholder="Category Name"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <select
              required
              value={catDeptId}
              onChange={(e) => setCatDeptId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              {activeDepartments.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.code} — {d.name}
                </option>
              ))}
            </select>
            <button
              type="submit"
              className="w-full rounded-lg bg-blue-600 px-3 py-2 text-sm font-semibold text-white hover:bg-blue-700"
            >
              Add Category
            </button>
          </form>
        </div>
      )}

      {/* Tab 3: Users & Staff */}
      {tab === "users" && (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-3 lg:col-span-2">
            <div className="flex items-center gap-2">
              <select
                value={roleFilter}
                onChange={(e) => setRoleFilter(e.target.value as UserRole | "")}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
              >
                <option value="">All Roles</option>
                {ALL_ROLES.map((r) => (
                  <option key={r} value={r}>
                    {ROLE_LABELS[r]}
                  </option>
                ))}
              </select>
            </div>
            <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
                  <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-3">User</th>
                      <th className="px-4 py-3">Role / Dept</th>
                      <th className="px-4 py-3">Status</th>
                      <th className="px-4 py-3 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {filteredUsers.map((u) => (
                      <tr key={u.id}>
                        <td className="px-4 py-3">
                          <div className="font-semibold text-slate-900">{u.full_name}</div>
                          <div className="text-xs text-slate-500">{u.email}</div>
                        </td>
                        <td className="px-4 py-3 text-xs">
                          <div className="font-semibold text-slate-800">
                            {ROLE_LABELS[u.role]}
                          </div>
                          {u.department && (
                            <div className="text-slate-500">{u.department.code}</div>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          <span
                            className={`rounded-full px-2 py-0.5 text-xs font-semibold ${
                              u.is_active
                                ? "bg-emerald-50 text-emerald-700"
                                : "bg-slate-100 text-slate-500"
                            }`}
                          >
                            {u.is_active ? "Active" : "Disabled"}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-right">
                          <button
                            type="button"
                            onClick={() => {
                              void apiRequest(`/admin/users/${u.id}`, {
                                method: "PATCH",
                                body: JSON.stringify({ is_active: !u.is_active }),
                              })
                                .then(() => {
                                  notify(`User ${u.email} updated.`);
                                  return loadAll();
                                })
                                .catch(fail);
                            }}
                            className="text-xs font-semibold text-blue-600 hover:underline"
                          >
                            {u.is_active ? "Deactivate" : "Reactivate"}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              void apiRequest("/admin/users", {
                method: "POST",
                body: JSON.stringify({
                  full_name: userName,
                  email: userEmail,
                  phone: userPhone.trim() || undefined,
                  password: userPassword,
                  role: userRole,
                  department_id: requiresDept ? userDeptId : null,
                }),
              })
                .then(() => {
                  setUserName("");
                  setUserEmail("");
                  setUserPhone("");
                  setUserPassword("");
                  notify("Account created.");
                  return loadAll();
                })
                .catch(fail);
            }}
            className="h-fit space-y-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
          >
            <h2 className="inline-flex items-center gap-1.5 text-sm font-bold text-slate-900">
              <Plus className="h-4 w-4" /> Create Staff / Role Account
            </h2>
            <input
              required
              value={userName}
              onChange={(e) => setUserName(e.target.value)}
              placeholder="Full Name"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              type="email"
              value={userEmail}
              onChange={(e) => setUserEmail(e.target.value)}
              placeholder="Email"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              value={userPhone}
              onChange={(e) => setUserPhone(e.target.value)}
              placeholder="Phone (optional)"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              minLength={8}
              type="password"
              value={userPassword}
              onChange={(e) => setUserPassword(e.target.value)}
              placeholder="Password (min 8 chars)"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <select
              value={userRole}
              onChange={(e) => setUserRole(e.target.value as UserRole)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              {ALL_ROLES.map((r) => (
                <option key={r} value={r}>
                  {ROLE_LABELS[r]}
                </option>
              ))}
            </select>
            {requiresDept && (
              <select
                required
                value={userDeptId}
                onChange={(e) => setUserDeptId(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {activeDepartments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.code} — {d.name}
                  </option>
                ))}
              </select>
            )}
            <button
              type="submit"
              className="w-full rounded-lg bg-blue-600 px-3 py-2 text-sm font-semibold text-white hover:bg-blue-700"
            >
              Create Account
            </button>
          </form>
        </div>
      )}

      {/* Tab 4: SLA Rules */}
      {tab === "sla" && (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-3 lg:col-span-2">
            <div className="flex justify-end">
              <button
                type="button"
                onClick={() => {
                  void apiRequest<SlaEvaluationReport>("/sla/evaluate", { method: "POST" })
                    .then((rep) => {
                      notify(
                        `SLA scan complete: evaluated ${rep.evaluated_count}, warnings ${rep.approaching_flagged}, L1 ${rep.level1_escalations}, L2 ${rep.level2_escalations}.`
                      );
                    })
                    .catch(fail);
                }}
                className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Run SLA Scan Now
              </button>
            </div>
            <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
              <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
                <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Rule &amp; Scope</th>
                    <th className="px-4 py-3">Targets</th>
                    <th className="px-4 py-3">Escalation</th>
                    <th className="px-4 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {slaRules.map((r) => (
                    <tr key={r.id}>
                      <td className="px-4 py-3">
                        <div className="font-semibold text-slate-900">{r.name}</div>
                        <div className="text-xs text-slate-500">
                          {r.category
                            ? `Category: ${r.category.name}`
                            : r.department
                              ? `Department: ${r.department.code}`
                              : "Global Fallback"}
                        </div>
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-700">
                        Resp: <strong>{r.response_target_hours}h</strong> · Res:{" "}
                        <strong>{r.resolution_target_hours}h</strong>
                        <div className="text-slate-400">
                          Warn at {r.approaching_threshold_pct}%
                        </div>
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-600">
                        L1: {r.escalate_to_supervisor ? "Supervisor" : "Off"}
                        <div className="text-slate-400">
                          L2:{" "}
                          {r.escalate_to_official_after_hours
                            ? `+${r.escalate_to_official_after_hours}h`
                            : "Off"}
                        </div>
                      </td>
                      <td className="px-4 py-3 text-right">
                        <button
                          type="button"
                          onClick={() => {
                            void apiRequest(`/admin/sla-rules/${r.id}`, {
                              method: "PATCH",
                              body: JSON.stringify({ is_active: !r.is_active }),
                            })
                              .then(() => {
                                notify(`SLA rule '${r.name}' toggled.`);
                                return loadAll();
                              })
                              .catch(fail);
                          }}
                          className="text-xs font-semibold text-blue-600 hover:underline"
                        >
                          {r.is_active ? "Disable" : "Enable"}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              void apiRequest("/admin/sla-rules", {
                method: "POST",
                body: JSON.stringify({
                  name: ruleName,
                  category_id: ruleScope === "category" ? ruleCatId : null,
                  department_id: ruleScope === "department" ? ruleDeptId : null,
                  response_target_hours: ruleRespHrs,
                  resolution_target_hours: ruleResHrs,
                  approaching_threshold_pct: ruleWarnPct,
                  escalate_to_supervisor: true,
                  escalate_to_official_after_hours: ruleL2Hrs,
                }),
              })
                .then(() => {
                  setRuleName("");
                  notify("SLA rule created.");
                  return loadAll();
                })
                .catch(fail);
            }}
            className="h-fit space-y-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
          >
            <h2 className="inline-flex items-center gap-1.5 text-sm font-bold text-slate-900">
              <Plus className="h-4 w-4" /> Create SLA Rule
            </h2>
            <input
              required
              value={ruleName}
              onChange={(e) => setRuleName(e.target.value)}
              placeholder="Rule Name"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <select
              value={ruleScope}
              onChange={(e) =>
                setRuleScope(e.target.value as "global" | "category" | "department")
              }
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="category">Category-Specific</option>
              <option value="department">Department-Wide</option>
              <option value="global">Global Fallback</option>
            </select>
            {ruleScope === "category" && (
              <select
                value={ruleCatId}
                onChange={(e) => setRuleCatId(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            )}
            {ruleScope === "department" && (
              <select
                value={ruleDeptId}
                onChange={(e) => setRuleDeptId(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.code} — {d.name}
                  </option>
                ))}
              </select>
            )}
            <div className="grid grid-cols-2 gap-2">
              <label className="text-xs text-slate-600">
                Response (h)
                <input
                  type="number"
                  min={1}
                  required
                  value={ruleRespHrs}
                  onChange={(e) => setRuleRespHrs(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </label>
              <label className="text-xs text-slate-600">
                Resolution (h)
                <input
                  type="number"
                  min={1}
                  required
                  value={ruleResHrs}
                  onChange={(e) => setRuleResHrs(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </label>
              <label className="text-xs text-slate-600">
                Warn at (%)
                <input
                  type="number"
                  min={10}
                  max={95}
                  required
                  value={ruleWarnPct}
                  onChange={(e) => setRuleWarnPct(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </label>
              <label className="text-xs text-slate-600">
                L2 After (h)
                <input
                  type="number"
                  min={1}
                  required
                  value={ruleL2Hrs}
                  onChange={(e) => setRuleL2Hrs(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </label>
            </div>
            <button
              type="submit"
              className="w-full rounded-lg bg-blue-600 px-3 py-2 text-sm font-semibold text-white hover:bg-blue-700"
            >
              Add SLA Rule
            </button>
          </form>
        </div>
      )}

      {/* Tab 5: Audit Logs */}
      {tab === "audit" && (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Timestamp</th>
                  <th className="px-4 py-3">Action</th>
                  <th className="px-4 py-3">Actor</th>
                  <th className="px-4 py-3">Summary</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {auditLogs.length === 0 ? (
                  <tr>
                    <td colSpan={4} className="px-4 py-8 text-center text-xs text-slate-500">
                      No administrative changes recorded yet.
                    </td>
                  </tr>
                ) : (
                  auditLogs.map((log) => (
                    <tr key={log.id}>
                      <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-500">
                        {formatDateTime(log.created_at)}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3">
                        <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-bold text-slate-700">
                          {log.action}
                        </span>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-700">
                        {log.actor?.full_name ?? "System"}
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-600">{log.summary}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
