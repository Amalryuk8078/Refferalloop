/* Typed client for the ReferLoop FastAPI backend. */

export const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");
const TOKEN_KEY = "referloop.token";

export function getToken(): string | null {
  try {
    return typeof window === "undefined" ? null : window.localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string | null) {
  try {
    if (token) window.localStorage.setItem(TOKEN_KEY, token);
    else window.localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* storage unavailable */
  }
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

function errorMessage(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((d: { loc?: (string | number)[]; msg?: string }) => {
        const field = d.loc?.filter((x) => x !== "body").join(".");
        return field ? `${field}: ${d.msg}` : d.msg;
      })
      .join("; ");
  }
  return "Something went wrong.";
}

export async function api<T>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  let body = init.body;
  if (init.json !== undefined) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(init.json);
  }
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, { ...init, headers, body, cache: "no-store" });
  } catch {
    throw new ApiError(0, `Cannot reach the ReferLoop API at ${API_URL}. Is the backend running?`);
  }
  if (!res.ok) {
    let detail: unknown;
    try {
      detail = (await res.json()).detail;
    } catch {
      detail = res.statusText;
    }
    if (res.status === 401) setToken(null);
    throw new ApiError(res.status, errorMessage(detail));
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

/* ---------- Types (mirror backend/app/schemas.py) ---------- */

export type EmploymentStatus = "CURRENT" | "FORMER";
export type DiscussionCategory = "DISCUSSION" | "INTERVIEW_QUESTION" | "SALARY_INSIGHT";
export type Difficulty = "EASY" | "MEDIUM" | "HARD";
export type InterviewOutcome = "OFFER" | "REJECTED" | "PENDING" | "WITHDREW";

export interface Membership {
  id: string;
  company_id: string;
  company_slug: string;
  company_name: string;
  badge_label: string;
  employment_status: EmploymentStatus;
  status: "PENDING" | "VERIFIED" | "EXPIRED" | "REVOKED";
  verification_method: string;
  verified_at: string | null;
  expires_at: string | null;
  revoked_reason: string | null;
}

export interface Me {
  id: string;
  public_alias: string;
  role: "USER" | "MODERATOR" | "ADMIN";
  account_email_masked: string;
  created_at: string;
  memberships: Membership[];
}

export interface AuthResponse {
  access_token: string;
  user: Me;
}

export interface AggregateRating {
  eligible: boolean;
  review_count: number;
  min_required: number;
  overall_average: number | null;
  categories: Record<string, number> | null;
  current_employee_count: number;
  former_employee_count: number;
}

export interface CompanyCard {
  id: string;
  slug: string;
  name: string;
  short_name: string;
  industry: string;
  headquarters: string;
  website: string;
  overview: string;
  employee_count_band: string;
  brand_color: string;
  logo_monogram: string;
  relationship_type: string;
  relationship_note: string | null;
  parent_company_name: string | null;
  verified_contributor_count: number;
  position_count: number;
  active_referral_count: number;
  published_review_count: number;
  discussion_count: number;
  overall_rating: number | null;
  work_life_balance_rating: number | null;
  top_positions: { id: string; title: string; rating: number | null }[];
}

export interface CompanyDomain {
  id: string;
  domain: string;
  is_primary: boolean;
  is_shared: boolean;
  is_ambiguous: boolean;
  requires_manual_review: boolean;
  status: string;
  notes: string | null;
}

export interface CompanyRelation {
  id: string;
  slug: string;
  name: string;
  relationship_type: string;
}

export interface CompanyDetail extends CompanyCard {
  domains: CompanyDomain[];
  parent_company: CompanyRelation | null;
  subsidiaries: CompanyRelation[];
  aggregate_rating: AggregateRating | null;
}

export interface Position {
  id: string;
  company_id: string;
  company_slug: string;
  slug: string;
  title: string;
  department: string;
  required_experience: string;
  technical_skills: string[];
  responsibilities: string;
  interview_process: string;
  salary_range: string;
  work_arrangement: string;
  career_progression: string;
  version: number;
  status: string;
  review_count: number;
  aggregate_rating: AggregateRating;
  updated_at: string;
}

export interface PositionRevision {
  id: string;
  company_id: string;
  company_slug: string;
  company_name: string;
  position_id: string | null;
  change_type: "CREATE" | "UPDATE";
  proposed_data: Record<string, unknown>;
  change_summary: string;
  badge_label: string;
  status: "PENDING" | "APPROVED" | "REJECTED";
  moderator_note: string | null;
  created_at: string;
}

export interface Referral {
  id: string;
  company_id: string;
  company_slug: string;
  company_name: string;
  position_id: string | null;
  position_title: string | null;
  title: string;
  department: string;
  location: string;
  experience_required: string;
  work_arrangement: string;
  job_code: string | null;
  description: string;
  application_instructions: string;
  contributor_alias: string;
  badge_label: string;
  employment_status: EmploymentStatus;
  status: string;
  report_count: number;
  is_mine: boolean;
  expires_at: string | null;
  created_at: string;
}

export const RATING_CATEGORIES = [
  ["technical_environment", "Technical environment"],
  ["actual_responsibilities", "Actual responsibilities"],
  ["work_life_balance", "Work-life balance"],
  ["salary_benefits", "Salary & benefits"],
  ["management", "Management"],
  ["learning_opportunities", "Learning opportunities"],
  ["career_growth", "Career growth"],
  ["work_pressure", "Work pressure (5 = manageable)"],
] as const;

export type RatingKey = (typeof RATING_CATEGORIES)[number][0];

export interface Review extends Record<RatingKey, number> {
  id: string;
  company_id: string;
  company_slug: string;
  position_id: string | null;
  position_title: string | null;
  employment_status: EmploymentStatus;
  tenure_label: string;
  headline: string;
  pros: string;
  cons: string;
  advice: string | null;
  overall_rating: number;
  badge_label: string;
  status: string;
  created_at: string;
}

export interface Comment {
  id: string;
  contributor_alias: string;
  badge_label: string;
  employment_status: EmploymentStatus;
  body: string;
  created_at: string;
}

export interface Discussion {
  id: string;
  company_id: string;
  company_slug: string;
  company_name: string;
  position_id: string | null;
  position_title: string | null;
  category: DiscussionCategory;
  title: string;
  body: string;
  salary_amount_text: string | null;
  interview_outcome: string | null;
  contributor_alias: string;
  badge_label: string;
  employment_status: EmploymentStatus;
  score: number;
  user_vote: number;
  comment_count: number;
  comments: Comment[];
  status: string;
  created_at: string;
}

export interface Contributor {
  contributor_alias: string;
  badge_label: string;
  employment_status: EmploymentStatus;
  verified_at: string | null;
  contribution_count: number;
}

export interface ViewerContext {
  authenticated: boolean;
  membership: Membership | null;
  permissions: string[];
  is_moderator: boolean;
}

export interface VerificationInitiateResponse {
  request_id: string;
  company_slug: string;
  company_name: string;
  domain: string;
  method: "EMAIL_OTP" | "MANUAL";
  status: string;
  ambiguity_flag: boolean;
  ambiguity_reason: string | null;
  expires_at: string | null;
  message: string;
  dev_otp_preview: string | null;
}

export interface VerificationHistoryItem {
  id: string;
  company_id: string;
  company_slug: string;
  company_name: string;
  event_type: string;
  detail: string;
  created_at: string;
}

export interface Appeal {
  id: string;
  user_alias: string;
  appeal_type: string;
  target_id: string;
  reason: string;
  status: string;
  moderator_note: string | null;
  created_at: string;
}

export interface VerificationRequestItem {
  id: string;
  user_alias: string;
  company_slug: string;
  company_name: string;
  work_email_masked: string;
  domain: string;
  employment_status: EmploymentStatus;
  method: string;
  status: string;
  ambiguity_flag: boolean;
  ambiguity_reason: string | null;
  evidence_note: string | null;
  created_at: string;
}

export interface ReportItem {
  id: string;
  company_id: string | null;
  target_type: "REFERRAL" | "REVIEW" | "DISCUSSION" | "INTERVIEW";
  target_id: string;
  reason: string;
  details: string;
  status: string;
  created_at: string;
}

export interface ModerationSummary {
  pending_verifications: number;
  pending_revisions: number;
  open_reports: number;
  pending_appeals: number;
}

export interface AdminMembership {
  id: string;
  user_alias: string;
  company_slug: string;
  company_name: string;
  badge_label: string;
  employment_status: EmploymentStatus;
  status: string;
  verification_method: string;
  expires_at: string | null;
}

export interface AuditLog {
  id: string;
  actor_alias: string | null;
  action: string;
  target_type: string;
  target_id: string;
  created_at: string;
}

/* ---------- Formatting helpers ---------- */

export function timeAgo(iso: string | null | undefined): string {
  if (!iso) return "";
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  if (s < 86400 * 30) return `${Math.floor(s / 86400)}d ago`;
  return new Date(iso).toLocaleDateString();
}

export function daysLeft(iso: string | null | undefined): number | null {
  if (!iso) return null;
  return Math.ceil((new Date(iso).getTime() - Date.now()) / 86400000);
}

export function initials(text: string): string {
  return (
    text
      .replace(/[^A-Za-z0-9 #-]/g, "")
      .split(/[\s#-]+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((w) => w[0]!.toUpperCase())
      .join("") || "RL"
  );
}

export const CATEGORY_LABEL: Record<string, string> = {
  DISCUSSION: "Discussion",
  INTERVIEW_EXPERIENCE: "Interview",
  INTERVIEW_QUESTION: "Tech question",
  SALARY_INSIGHT: "Salary",
};

export interface Interview {
  id: string;
  company_id: string;
  company_slug: string;
  company_name: string;
  company_monogram: string;
  company_color: string;
  position_id: string | null;
  position_title: string;
  experience_level: string;
  interview_period: string;
  rounds_count: number;
  difficulty: Difficulty;
  outcome: InterviewOutcome | null;
  topics: string[];
  questions_asked: string[];
  technical_summary: string;
  hr_experience: string | null;
  contributor_alias: string;
  badge_label: string;
  employment_status: EmploymentStatus;
  status: string;
  created_at: string;
}

export const DIFFICULTY_LABEL: Record<Difficulty, string> = { EASY: "Easy", MEDIUM: "Medium", HARD: "Hard" };
export const OUTCOME_LABEL: Record<InterviewOutcome, string> = {
  OFFER: "Offer received",
  REJECTED: "Rejected",
  PENDING: "Pending",
  WITHDREW: "Withdrew",
};
