export type UserRole =
  | "CITIZEN"
  | "MUNICIPAL_STAFF"
  | "DEPARTMENT_SUPERVISOR"
  | "MUNICIPAL_ADMIN"
  | "HIGHER_OFFICIAL";

export type ComplaintStatus =
  | "SUBMITTED"
  | "UNDER_REVIEW"
  | "ASSIGNED"
  | "IN_PROGRESS"
  | "RESOLVED"
  | "REOPENED"
  | "REJECTED";

export type MediaKind = "REPORT_EVIDENCE" | "RESOLUTION_EVIDENCE";

export type ComplaintEventType =
  | "COMPLAINT_SUBMITTED"
  | "DEPARTMENT_ROUTED"
  | "STATUS_CHANGED"
  | "STAFF_ASSIGNED"
  | "STAFF_REASSIGNED"
  | "RESOLUTION_SUBMITTED"
  | "COMPLAINT_REOPENED"
  | "COMPLAINT_REJECTED"
  | "SLA_ESCALATED";

export type SlaState =
  | "ON_TRACK"
  | "APPROACHING_DEADLINE"
  | "OVERDUE"
  | "MET"
  | "BREACHED_RESOLVED"
  | "EXEMPT";

export type NotificationKind =
  | "COMPLAINT_SUBMITTED"
  | "STATUS_UPDATED"
  | "COMPLAINT_RESOLVED"
  | "COMPLAINT_REJECTED"
  | "STAFF_ASSIGNED"
  | "SLA_APPROACHING"
  | "SLA_BREACHED";

export interface ComplaintSlaInfo {
  sla_status: SlaState;
  response_due_at: string | null;
  resolution_due_at: string | null;
  first_responded_at: string | null;
  is_overdue: boolean;
  remaining_hours: number | null;
  overdue_hours: number | null;
  escalation_level: number;
}

export interface ComplaintEscalation {
  id: string;
  from_level: number;
  to_level: number;
  escalated_to_role: UserRole;
  reason: string;
  created_at: string;
}

export interface SlaEvaluationReport {
  evaluated_count: number;
  approaching_flagged: number;
  level1_escalations: number;
  level2_escalations: number;
}

export interface NotificationItem {
  id: string;
  complaint_id: string | null;
  kind: NotificationKind;
  title: string;
  message: string;
  is_read: boolean;
  read_at: string | null;
  email_sent: boolean;
  created_at: string;
}

export interface NotificationList {
  unread_count: number;
  items: NotificationItem[];
}

export interface AdminDepartment {
  id: string;
  code: string;
  name: string;
  description: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface AdminCategory {
  id: string;
  slug: string;
  name: string;
  description: string | null;
  default_department: DepartmentBrief;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface AdminUser {
  id: string;
  full_name: string;
  email: string;
  phone: string | null;
  role: UserRole;
  department: DepartmentBrief | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface AdminSlaRule {
  id: string;
  name: string;
  category_id: string | null;
  department_id: string | null;
  category: CategoryBrief | null;
  department: DepartmentBrief | null;
  response_target_hours: number;
  resolution_target_hours: number;
  approaching_threshold_pct: number;
  escalate_to_supervisor: boolean;
  escalate_to_official_after_hours: number | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface AdminAuditLogEntry {
  id: string;
  action: string;
  target_type: string;
  target_id: string;
  summary: string;
  metadata_json: Record<string, unknown> | null;
  actor: ActorBrief | null;
  created_at: string;
}

export interface DepartmentBrief {
  id: string;
  code: string;
  name: string;
}

export interface CategoryBrief {
  id: string;
  slug: string;
  name: string;
}

export interface CategoryOut {
  id: string;
  slug: string;
  name: string;
  description: string | null;
  default_department: DepartmentBrief;
}

export interface UserProfile {
  id: string;
  full_name: string;
  email: string;
  phone: string | null;
  role: UserRole;
  department: DepartmentBrief | null;
  is_active: boolean;
  created_at: string;
}

export interface StaffMember {
  id: string;
  full_name: string;
  email: string;
  role: UserRole;
  department: DepartmentBrief | null;
}

export interface TokenPairResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: UserProfile;
}

export interface ComplaintMedia {
  id: string;
  media_kind: MediaKind;
  file_url: string;
  mime_type: string;
  file_size_bytes: number;
  created_at: string;
}

export interface ComplaintEventPublic {
  id: string;
  event_type: ComplaintEventType;
  from_status: ComplaintStatus | null;
  to_status: ComplaintStatus | null;
  comment: string | null;
  created_at: string;
}

export interface ActorBrief {
  id: string;
  full_name: string;
  role: UserRole;
}

export interface CitizenReporterBrief {
  id: string;
  full_name: string;
  email: string;
  phone: string | null;
}

export interface ComplaintAssignment {
  id: string;
  assigned_to: ActorBrief;
  assigned_by: ActorBrief;
  note: string | null;
  created_at: string;
}

export interface ComplaintEventStaff extends ComplaintEventPublic {
  is_public: boolean;
  actor: ActorBrief | null;
}

export interface PublicComplaintSummary {
  id: string;
  tracking_code: string;
  title: string;
  status: ComplaintStatus;
  category: CategoryBrief;
  department: DepartmentBrief;
  latitude: number;
  longitude: number;
  address_landmark: string | null;
  thumbnail_url: string | null;
  elapsed_hours: number;
  sla: ComplaintSlaInfo;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
}

export interface PublicComplaintList {
  total: number;
  limit: number;
  offset: number;
  items: PublicComplaintSummary[];
}

export interface PublicComplaintDetail {
  id: string;
  tracking_code: string;
  title: string;
  description: string;
  status: ComplaintStatus;
  category: CategoryBrief;
  department: DepartmentBrief;
  latitude: number;
  longitude: number;
  address_landmark: string | null;
  rejection_reason: string | null;
  resolution_notes: string | null;
  resolved_at: string | null;
  elapsed_hours: number;
  sla: ComplaintSlaInfo;
  media_items: ComplaintMedia[];
  events: ComplaintEventPublic[];
  created_at: string;
  updated_at: string;
}

export interface CitizenComplaintSummary {
  id: string;
  tracking_code: string;
  title: string;
  status: ComplaintStatus;
  category: CategoryBrief;
  department: DepartmentBrief;
  latitude: number;
  longitude: number;
  address_landmark: string | null;
  thumbnail_url: string | null;
  sla: ComplaintSlaInfo;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
}

export interface CitizenComplaintDetail {
  id: string;
  tracking_code: string;
  title: string;
  description: string;
  status: ComplaintStatus;
  category: CategoryBrief;
  department: DepartmentBrief;
  latitude: number;
  longitude: number;
  address_landmark: string | null;
  rejection_reason: string | null;
  resolution_notes: string | null;
  resolved_at: string | null;
  sla: ComplaintSlaInfo;
  escalations: ComplaintEscalation[];
  media_items: ComplaintMedia[];
  events: ComplaintEventPublic[];
  created_at: string;
  updated_at: string;
}

export interface StaffComplaintSummary {
  id: string;
  tracking_code: string;
  title: string;
  status: ComplaintStatus;
  category: CategoryBrief;
  department: DepartmentBrief;
  assigned_staff: ActorBrief | null;
  latitude: number;
  longitude: number;
  address_landmark: string | null;
  thumbnail_url: string | null;
  sla: ComplaintSlaInfo;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
}

export interface StaffComplaintDetail {
  id: string;
  tracking_code: string;
  title: string;
  description: string;
  status: ComplaintStatus;
  category: CategoryBrief;
  department: DepartmentBrief;
  reporter: CitizenReporterBrief;
  assigned_staff: ActorBrief | null;
  latitude: number;
  longitude: number;
  address_landmark: string | null;
  rejection_reason: string | null;
  resolution_notes: string | null;
  resolved_at: string | null;
  sla: ComplaintSlaInfo;
  escalations: ComplaintEscalation[];
  media_items: ComplaintMedia[];
  assignments: ComplaintAssignment[];
  events: ComplaintEventStaff[];
  created_at: string;
  updated_at: string;
}
