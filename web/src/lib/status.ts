import type {
  ComplaintEventType,
  ComplaintStatus,
  SlaState,
  UserRole,
} from "../types/api";

export const ALL_STATUSES: ComplaintStatus[] = [
  "SUBMITTED",
  "UNDER_REVIEW",
  "ASSIGNED",
  "IN_PROGRESS",
  "RESOLVED",
  "REOPENED",
  "REJECTED",
];

export const STATUS_META: Record<
  ComplaintStatus,
  { label: string; badgeClass: string; pinColor: string }
> = {
  SUBMITTED: {
    label: "Submitted",
    badgeClass: "bg-slate-100 text-slate-700 ring-slate-300",
    pinColor: "#475569",
  },
  UNDER_REVIEW: {
    label: "Under Review",
    badgeClass: "bg-sky-50 text-sky-700 ring-sky-200",
    pinColor: "#0284c7",
  },
  ASSIGNED: {
    label: "Assigned",
    badgeClass: "bg-indigo-50 text-indigo-700 ring-indigo-200",
    pinColor: "#4f46e5",
  },
  IN_PROGRESS: {
    label: "In Progress",
    badgeClass: "bg-amber-50 text-amber-800 ring-amber-200",
    pinColor: "#d97706",
  },
  RESOLVED: {
    label: "Resolved",
    badgeClass: "bg-emerald-50 text-emerald-700 ring-emerald-200",
    pinColor: "#059669",
  },
  REOPENED: {
    label: "Reopened",
    badgeClass: "bg-orange-50 text-orange-800 ring-orange-200",
    pinColor: "#ea580c",
  },
  REJECTED: {
    label: "Rejected",
    badgeClass: "bg-rose-50 text-rose-700 ring-rose-200",
    pinColor: "#e11d48",
  },
};

export const ROLE_LABELS: Record<UserRole, string> = {
  CITIZEN: "Citizen",
  MUNICIPAL_STAFF: "Municipal Staff",
  DEPARTMENT_SUPERVISOR: "Department Supervisor",
  MUNICIPAL_ADMIN: "Municipal Admin",
  HIGHER_OFFICIAL: "Higher Official",
};

export const EVENT_LABELS: Record<ComplaintEventType, string> = {
  COMPLAINT_SUBMITTED: "Report Submitted",
  DEPARTMENT_ROUTED: "Routed to Department",
  STATUS_CHANGED: "Status Updated",
  STAFF_ASSIGNED: "Staff Assigned",
  STAFF_REASSIGNED: "Staff Reassigned",
  RESOLUTION_SUBMITTED: "Resolution Submitted",
  COMPLAINT_REOPENED: "Complaint Reopened",
  COMPLAINT_REJECTED: "Complaint Rejected",
  SLA_ESCALATED: "SLA Escalated",
};

export const SLA_META: Record<SlaState, { label: string; badgeClass: string }> = {
  ON_TRACK: {
    label: "On Track",
    badgeClass: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  },
  APPROACHING_DEADLINE: {
    label: "Approaching SLA",
    badgeClass: "bg-amber-50 text-amber-800 ring-amber-300",
  },
  OVERDUE: {
    label: "SLA Overdue",
    badgeClass: "bg-rose-50 text-rose-700 ring-rose-300",
  },
  MET: {
    label: "Within SLA",
    badgeClass: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  },
  BREACHED_RESOLVED: {
    label: "Resolved Late",
    badgeClass: "bg-orange-50 text-orange-800 ring-orange-200",
  },
  EXEMPT: {
    label: "No SLA",
    badgeClass: "bg-slate-100 text-slate-500 ring-slate-200",
  },
};

export function formatDateTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatElapsed(hours: number, status: ComplaintStatus): string {
  const text =
    hours < 1
      ? `${Math.max(1, Math.round(hours * 60))}m`
      : hours < 48
        ? `${hours.toFixed(1)}h`
        : `${(hours / 24).toFixed(1)}d`;
  if (status === "RESOLVED") return `Resolved in ${text}`;
  if (status === "REJECTED") return `Closed in ${text}`;
  return `Open ${text}`;
}

export function isMunicipalRole(role: UserRole): boolean {
  return (
    role === "MUNICIPAL_STAFF" ||
    role === "DEPARTMENT_SUPERVISOR" ||
    role === "MUNICIPAL_ADMIN"
  );
}
