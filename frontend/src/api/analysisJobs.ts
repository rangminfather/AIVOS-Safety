import { apiGet, apiPost } from "./client";
import type { AnalysisJob } from "../types/analysisJob";

export function getAnalysisJobs() {
  return apiGet<AnalysisJob[]>("/analysis-jobs/");
}

export function createAnalysisJob(payload: {
  video_source_id: number;
  name: string;
  selected_models?: string[];
  recommended_models?: string[];
}) {
  return apiPost<AnalysisJob>("/analysis-jobs/", payload);
}

export function startJob(jobId: number) {
  return apiPost<AnalysisJob>(`/analysis-jobs/${jobId}/start`, {});
}

export function stopJob(jobId: number) {
  return apiPost<AnalysisJob>(`/analysis-jobs/${jobId}/stop`, {});
}

export function deleteJob(jobId: number) {
  return import("./client").then(({ apiDelete }) => apiDelete(`/analysis-jobs/${jobId}`));
}
