import { apiGet, apiPost } from "./client";

export interface FeedbackItem {
  id: number;
  job_id: number;
  event_id: number | null;
  feedback_type: "fp" | "fn" | "tp";
  class_label: string | null;
  notes: string | null;
  created_at: string;
}

export interface FeedbackSummary {
  fp: number;
  fn: number;
  tp: number;
  total: number;
}

export function postFeedback(payload: {
  job_id: number;
  event_id?: number;
  feedback_type: "fp" | "fn" | "tp";
  class_label?: string;
  notes?: string;
}) {
  return apiPost<FeedbackItem>("/feedback/", payload);
}

export function getFeedbackSummary(jobId: number) {
  return apiGet<FeedbackSummary>(`/feedback/summary/${jobId}`);
}

export function getFeedbackList(jobId: number) {
  return apiGet<FeedbackItem[]>(`/feedback/?job_id=${jobId}`);
}
