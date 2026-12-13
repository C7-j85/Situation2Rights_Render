export type Urgency = "RED" | "AMBER" | "GREEN" | "UNCERTAIN";
export type Classification = "applicable" | "conditionally_applicable" | "not_applicable" | "insufficient_information";

export interface UrgencyAssessment {
  level: Urgency;
  indicators: { level: string; category: string; matched: string }[];
  guidance: string;
  resources: { name: string; contact: string; source_url: string }[];
  resources_note: string;
}
export interface Question {
  key: string;
  question: string;
  answer_type: "yes_no" | "text" | "date" | "choice";
  options: string[];
  progress: { asked: number; max: number };
}
export interface Provision {
  evidence_id: string; citation: string; heading: string; part: string; document: string; doc_type: string;
  jurisdiction: string; unit: string; number: string; version_id: string; source_url: string; pages: [number, number];
  status_in_edition: string; exact_text: string; matched_clauses: string[]; matched_text: string;
  classification: Classification; reasoning: string; plain_explanation: string; conditions: string[]; exceptions: string[];
  missing_facts: string[]; supporting_quote: string;
  counter_points: { kind: string; argument: string }[];
  verification: { status: string; checks: Record<string, unknown>; warnings: string[] };
}
export interface LimitationAssessment {
  remedy_id: string; remedy_name?: string; remedy_note?: string; status: string; reason: string; deadline: string;
  days_remaining: number | null; trigger_event: string; trigger_date: string; period: string; source: string; notes: string[];
}
export interface ActionItem { text: string; basis: "statutory" | "practical"; evidence_ids: string[] }
export interface ActionPlan {
  next_steps: ActionItem[]; documents_to_preserve: ActionItem[]; authorities: ActionItem[]; deadlines_to_verify: ActionItem[];
  precautions: ActionItem[]; avoid_without_advice: ActionItem[]; seek_legal_help_when: string[];
}
export interface Report {
  disclaimer: string; session_id: string; jurisdiction: string;
  situation: { summary: string; facts: Record<string, any>; user_description: string; clarifications: { question: string; answer: string }[] };
  urgency: UrgencyAssessment; provisions: Provision[]; withheld_count: number; limitation: LimitationAssessment[];
  action_plan: ActionPlan; verification_summary: Record<string, number>; notes: string[]; coverage: string[];
  engine: { llm_used: boolean; dense_retrieval: boolean; orchestrator: string; queries: string[] };
}
export interface SessionView {
  session_id: string; status: "needs_clarification" | "completed" | "out_of_scope" | "error" | "in_progress";
  stop_reason: string; urgency: UrgencyAssessment | Record<string, never>; question: Question | null; notes: string[];
  report: Report | null; disclaimer: string; timings?: Record<string, number>;
}
export interface DocVersion { version_id: string; status: string; sha256: string; registered_at: string; edition_as_on: string; file_origin: string; path: string; validation_passed: boolean | null; problems: string[]; notes: string[] }
export interface AdminDoc { doc_id: string; title: string; doc_type: string; active: string | null; index?: boolean; note?: string; versions: DocVersion[] }
