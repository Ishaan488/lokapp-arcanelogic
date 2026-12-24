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
  | "COMPLAINT_REJECTED";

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
  media_items: ComplaintMedia[];
  assignments: ComplaintAssignment[];
  events: ComplaintEventStaff[];
  created_at: string;
  updated_at: string;
}
