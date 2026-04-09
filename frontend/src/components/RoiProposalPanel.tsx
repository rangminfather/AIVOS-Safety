import { useEffect, useState } from "react";
import { getProposals, confirmProposal, patchProposal, type RoiProposal } from "../api/roiProposals";

interface Props {
  jobId: number;
  onAccepted?: () => void; // ROI 확정 후 부모에서 ROI 목록 갱신용
}

const STATUS_LABEL: Record<string, string> = {
  pending:        "대기",
  confirmed:      "수락됨",
  rejected:       "거절됨",
  auto_confirmed: "자동확정",
};
const STATUS_COLOR: Record<string, string> = {
  pending:        "#f59e0b",
  confirmed:      "#22c55e",
  rejected:       "var(--text-muted)",
  auto_confirmed: "#38bdf8",
};

export default function RoiProposalPanel({ jobId, onAccepted }: Props) {
  const [proposals, setProposals] = useState<RoiProposal[]>([]);
  const [loading, setLoading] = useState(false);
  const [actionId, setActionId] = useState<number | null>(null);

  async function load() {
    try {
      const data = await getProposals(jobId);
      setProposals(data);
    } catch {
      // 무시
    }
  }

  useEffect(() => {
    load();
    const timer = setInterval(load, 10_000);
    return () => clearInterval(timer);
  }, [jobId]);

  async function handleAccept(proposal: RoiProposal) {
    setActionId(proposal.id);
    setLoading(true);
    try {
      await confirmProposal(proposal.id);
      await load();
      onAccepted?.();
    } finally {
      setLoading(false);
      setActionId(null);
    }
  }

  async function handleReject(proposal: RoiProposal) {
    setActionId(proposal.id);
    setLoading(true);
    try {
      await patchProposal(proposal.id, { status: "rejected" });
      await load();
    } finally {
      setLoading(false);
      setActionId(null);
    }
  }

  const pending = proposals.filter((p) => p.status === "pending");
  const recent  = proposals.filter((p) => p.status !== "pending").slice(0, 3);

  if (proposals.length === 0) {
    return (
      <div style={{ marginTop: 8, padding: "10px 14px", background: "var(--bg-surface)", border: "1px solid var(--bg-elevated)", borderRadius: 6 }}>
        <span style={{ fontSize: 12, color: "var(--text-muted)" }}>AI ROI 제안 없음 — 전차선 탐지 후 자동 생성됩니다</span>
      </div>
    );
  }

  return (
    <div style={{ marginTop: 8, padding: "10px 14px", background: "var(--bg-surface)", border: "1px solid #334155", borderRadius: 6 }}>
      <div style={{ fontSize: 12, color: "var(--text-muted)", fontWeight: 600, marginBottom: 8 }}>
        AI ROI 제안
        {pending.length > 0 && (
          <span style={{
            marginLeft: 8, padding: "1px 7px", borderRadius: 10,
            background: "#92400e", color: "#fbbf24", fontSize: 11,
          }}>
            {pending.length}건 대기
          </span>
        )}
      </div>

      {/* 대기 중 제안 */}
      {pending.map((p) => (
        <div key={p.id} style={{
          marginBottom: 8, padding: "8px 10px",
          background: "var(--bg-elevated)", border: "1px solid #f59e0b44", borderRadius: 5,
        }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 6 }}>
            <span style={{ fontSize: 12, fontWeight: 600, color: "#f59e0b" }}>제안 #{p.id}</span>
            <span style={{ fontSize: 11, color: "var(--text-secondary)" }}>
              신뢰도 {(p.confidence_score * 100).toFixed(0)}%
            </span>
            <span style={{ fontSize: 11, color: "var(--text-muted)" }}>
              {p.frame_count}프레임
            </span>
            <span style={{ fontSize: 11, color: "var(--text-muted)", marginLeft: "auto" }}>
              {new Date(p.created_at).toLocaleTimeString("ko-KR", { hour: "2-digit", minute: "2-digit" })}
            </span>
          </div>
          <div style={{ fontSize: 11, color: "var(--text-muted)", marginBottom: 8 }}>
            꼭짓점 {p.polygon_points.length}개
          </div>
          <div style={{ display: "flex", gap: 6 }}>
            <button
              onClick={() => handleAccept(p)}
              disabled={loading && actionId === p.id}
              style={{
                padding: "4px 12px", fontSize: 12, borderRadius: 4,
                background: "#16a34a", color: "#fff", border: "none", cursor: "pointer",
              }}
            >
              {loading && actionId === p.id ? "처리 중..." : "✓ 수락 (ROI 등록)"}
            </button>
            <button
              onClick={() => handleReject(p)}
              disabled={loading && actionId === p.id}
              style={{
                padding: "4px 12px", fontSize: 12, borderRadius: 4,
                background: "none", color: "var(--text-muted)", border: "1px solid #334155", cursor: "pointer",
              }}
            >
              ✕ 거절
            </button>
          </div>
        </div>
      ))}

      {/* 최근 처리된 제안 (접힌 형태) */}
      {recent.length > 0 && (
        <div style={{ marginTop: pending.length > 0 ? 8 : 0 }}>
          <div style={{ fontSize: 11, color: "var(--text-muted)", marginBottom: 4 }}>최근 처리됨</div>
          {recent.map((p) => (
            <div key={p.id} style={{
              display: "flex", alignItems: "center", gap: 8,
              fontSize: 11, color: "var(--text-muted)", padding: "3px 0",
            }}>
              <span>제안 #{p.id}</span>
              <span style={{ color: STATUS_COLOR[p.status] ?? "var(--text-muted)" }}>
                {STATUS_LABEL[p.status] ?? p.status}
              </span>
              <span style={{ marginLeft: "auto" }}>
                {new Date(p.created_at).toLocaleTimeString("ko-KR", { hour: "2-digit", minute: "2-digit" })}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
