import { apiGet, apiPost } from "./client";

export interface RoiConfig {
  id: number;
  job_id: number;
  name: string;
  polygon_points: string;  // JSON 문자열
  rule_type: string;
  created_at: string;
}

export function getRoiList(jobId: number) {
  return apiGet<RoiConfig[]>(`/roi/${jobId}`);
}

export function createRoi(payload: {
  job_id: number;
  name: string;
  polygon_points: number[][];
  rule_type?: string;
}) {
  return apiPost<RoiConfig>("/roi/", payload);
}

export async function deleteRoi(roiId: number) {
  const res = await fetch(`http://localhost:8000/roi/${roiId}`, { method: "DELETE" });
  if (!res.ok) throw new Error("ROI 삭제 실패");
}
