import { apiGet } from "./client";

export interface AnalysisEvent {
  id: number;
  job_id: number;
  event_type: string;
  event_level: string | null;
  message: string | null;
  created_at: string;
}

export function getEvents(jobId: number, limit = 50) {
  return apiGet<AnalysisEvent[]>(`/events/?job_id=${jobId}&limit=${limit}`);
}
