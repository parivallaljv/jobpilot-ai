export interface Job {
  id: string; title: string; company: string; location: string; work_mode: string;
  description: string; source_url: string; source: string; posted_at: string | null;
  discovered_at: string; salary_min: number | null; experience_min: number | null;
  required_skills: string[]; matched_skills: string[]; missing_skills: string[];
  match_score: number | null; score_breakdown: Record<string, { ratio: number; points: number; max: number }>;
  recommendation: string; match_explanation: string;
}
export interface JobCreated { job: Job; duplicate: boolean }
export interface Application {
  id: string; job_id: string; title: string; company: string; status: string; match_score: number | null;
  applied_at: string | null; follow_up_at: string | null; notes: string;
  interviews: { round: string; at: string | null; notes: string }[]; has_drafts: boolean;
  drafts?: Drafts | null;
}
export interface Drafts {
  pack: { tailored_summary: string; resume_bullets: string[]; cover_letter: string; recruiter_message: string };
  interview: Record<string, string[]>; warnings: string[]; validated: boolean; approved: boolean; profile_version?: number;
}
export interface Stats {
  jobs_total: number; jobs_analyzed: number; avg_match_score: number | null; by_status: Record<string, number>;
  applied_total: number; response_rate_pct: number | null; interview_rate_pct: number | null; offers: number;
  top_missing_skills: [string, number][]; due_followups: number;
  upcoming_interviews: { job: string; company: string; round: string; at: string }[];
}
export interface AIStat { task: string; calls: number; input_tokens: number; output_tokens: number; avg_latency_ms: number; errors: number; est_cost_usd: number | null }
