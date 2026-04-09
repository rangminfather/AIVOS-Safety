import { apiGet, apiPost } from "./client";

const API = "http://localhost:8000";

export interface RoiProposal {
  id: number;
  job_id: number;
  polygon_points: number[][];
  status: "pending" | "confirmed" | "rejected" | "auto_confirmed";
  confidence_score: number;
  frame_count: number;
  confirmed_polygon: number[][] | null;
  created_at: string;
  reviewed_at: string | null;
}

export function getProposals(jobId: number) {
  return apiGet<RoiProposal[]>(`/roi-proposals/?job_id=${jobId}`);
}

export function getPendingCount(jobId: number) {
  return apiGet<{ count: number }>(`/roi-proposals/pending-count?job_id=${jobId}`);
}

export async function patchProposal(
  id: number,
  payload: { status?: string; polygon_points?: number[][] }
) {
  const res = await fetch(`${API}/roi-proposals/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("제안 수정 실패");
  return res.json() as Promise<RoiProposal>;
}

export function confirmProposal(id: number) {
  return apiPost<{ ok: boolean; roi_config_id: number }>(`/roi-proposals/${id}/confirm`, {});
}
