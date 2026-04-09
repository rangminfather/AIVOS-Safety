import { useEffect, useRef, useState } from "react";
import { getEvents, type AnalysisEvent } from "../api/events";
import { postFeedback, getFeedbackSummary, type FeedbackSummary } from "../api/feedback";

const LEVEL_COLOR: Record<string, string> = {
  info:     "var(--text-secondary)",
  warning:  "#f59e0b",
  critical: "#ef4444",
};

const REFRESH_MS = 4000;

interface Props {
  jobId: number;
  running: boolean;
}

type TypeFilter  = "all" | "detection" | "intrusion" | "clearance";
type LevelFilter = "all" | "critical" | "warning" | "info";

const TYPE_OPTIONS:  { value: TypeFilter;  label: string }[] = [
  { value: "all",        label: "전체" },
  { value: "detection",  label: "탐지" },
  { value: "intrusion",  label: "침범" },
  { value: "clearance",  label: "이격" },
];
const LEVEL_OPTIONS: { value: LevelFilter; label: string }[] = [
  { value: "all",      label: "전체" },
  { value: "critical", label: "위험" },
  { value: "warning",  label: "경고" },
  { value: "info",     label: "정보" },
];

export default function EventLog({ jobId, running }: Props) {
  const [events, setEvents] = useState<AnalysisEvent[]>([]);
  const [summary, setSummary] = useState<FeedbackSummary | null>(null);
  const [feedbackMap, setFeedbackMap] = useState<Record<number, string>>({});
  const [sending, setSending] = useState<number | null>(null);
  const [typeFilter,  setTypeFilter]  = useState<TypeFilter>("all");
  const [levelFilter, setLevelFilter] = useState<LevelFilter>("all");
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  async function load() {
    try {
      const [data, sum] = await Promise.all([
        getEvents(jobId, 50),
        getFeedbackSummary(jobId),
      ]);
      setEvents(data);
      setSummary(sum);
    } catch {
      // 조회 실패 시 무시
    }
  }

  useEffect(() => {
    load();
    if (running) {
      timerRef.current = setInterval(load, REFRESH_MS);
    }
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, [jobId, running]);

  async function handleFeedback(eventId: number, type: "fp" | "fn" | "tp") {
    if (feedbackMap[eventId]) return; // 이미 피드백 완료
    setSending(eventId);
    try {
      await postFeedback({ job_id: jobId, event_id: eventId, feedback_type: type });
      setFeedbackMap((prev) => ({ ...prev, [eventId]: type }));
      const sum = await getFeedbackSummary(jobId);
      setSummary(sum);
    } finally {
      setSending(null);
    }
  }

  const filtered = events.filter((e) => {
    if (typeFilter  !== "all" && e.event_type  !== typeFilter)  return false;
    if (levelFilter !== "all" && (e.event_level ?? "info") !== levelFilter) return false;
    return true;
  });

  return (
    <div style={{ marginTop: 10 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 6, flexWrap: "wrap" }}>
        <span style={{ fontWeight: 600, fontSize: 13 }}>이벤트 로그</span>
        <span style={{ fontSize: 11, color: "var(--text-secondary)" }}>
          {running ? `${REFRESH_MS / 1000}초마다 갱신` : "정지됨"}
        </span>

        {/* 타입 필터 */}
        <div style={{ display: "flex", gap: 3 }}>
          {TYPE_OPTIONS.map((o) => (
            <button
              key={o.value}
              onClick={() => setTypeFilter(o.value)}
              style={{
                fontSize: 10, padding: "2px 7px", borderRadius: 3, cursor: "pointer",
                background: typeFilter === o.value ? "#1e40af" : "var(--bg-elevated)",
                color: typeFilter === o.value ? "#93c5fd" : "var(--text-muted)",
                border: `1px solid ${typeFilter === o.value ? "#3b82f6" : "var(--border)"}`,
              }}
            >{o.label}</button>
          ))}
        </div>

        {/* 레벨 필터 */}
        <div style={{ display: "flex", gap: 3 }}>
          {LEVEL_OPTIONS.map((o) => (
            <button
              key={o.value}
              onClick={() => setLevelFilter(o.value)}
              style={{
                fontSize: 10, padding: "2px 7px", borderRadius: 3, cursor: "pointer",
                background: levelFilter === o.value ? "var(--bg-elevated)" : "none",
                color: levelFilter === o.value
                  ? (o.value === "critical" ? "#ef4444" : o.value === "warning" ? "#f59e0b" : "var(--text-secondary)")
                  : "var(--text-muted)",
                border: `1px solid ${levelFilter === o.value ? "var(--border)" : "transparent"}`,
              }}
            >{o.label}</button>
          ))}
        </div>

        {/* 피드백 집계 */}
        {summary && summary.total > 0 && (
          <div style={{ display: "flex", gap: 6, fontSize: 11 }}>
            <span style={{ color: "#22c55e" }}>✓ {summary.tp}</span>
            <span style={{ color: "#ef4444" }}>✗ {summary.fp}</span>
            <span style={{ color: "#f59e0b" }}>? {summary.fn}</span>
          </div>
        )}

        <button
          onClick={load}
          style={{ marginLeft: "auto", fontSize: 11, padding: "2px 8px" }}
        >
          새로고침
        </button>

        {/* 학습 데이터 내보내기 */}
        {summary && summary.total > 0 && (
          <a
            href={`http://localhost:8000/feedback/export/${jobId}`}
            download
            style={{
              fontSize: 11, padding: "2px 8px",
              background: "var(--bg-elevated)", color: "var(--text-secondary)",
              border: "1px solid #334155", borderRadius: 4,
              textDecoration: "none",
            }}
          >
            📥 내보내기
          </a>
        )}
      </div>

      <div
        style={{
          maxHeight: 220,
          overflowY: "auto",
          border: "1px solid var(--bg-elevated)",
          borderRadius: 4,
          background: "var(--bg-surface)",
          fontFamily: "monospace",
          fontSize: 12,
        }}
      >
        {filtered.length === 0 ? (
          <div style={{ padding: "10px 12px", color: "var(--text-muted)" }}>
            {events.length === 0 ? "탐지 이벤트 없음" : "필터 조건에 맞는 이벤트 없음"}
          </div>
        ) : (
          filtered.map((e) => {
            const fb = feedbackMap[e.id];
            return (
              <div
                key={e.id}
                style={{
                  padding: "4px 12px",
                  borderBottom: "1px solid var(--bg-elevated)",
                  color: LEVEL_COLOR[e.event_level ?? "info"] ?? "var(--text-secondary)",
                  display: "flex",
                  alignItems: "center",
                  gap: 6,
                }}
              >
                <span style={{ color: "var(--text-muted)", marginRight: 4, flexShrink: 0 }}>
                  {new Date(e.created_at).toLocaleTimeString()}
                </span>
                <span style={{ flex: 1, minWidth: 0, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                  [{e.event_level?.toUpperCase() ?? "INFO"}] {e.message}
                </span>

                {/* 피드백 버튼 */}
                {fb ? (
                  <span style={{
                    fontSize: 10, padding: "1px 5px", borderRadius: 3, flexShrink: 0,
                    background: fb === "tp" ? "#166534" : fb === "fp" ? "#7f1d1d" : "#78350f",
                    color: "#fff",
                  }}>
                    {fb === "tp" ? "✓ 정탐" : fb === "fp" ? "✗ 오탐" : "? 미탐"}
                  </span>
                ) : (
                  <div style={{ display: "flex", gap: 3, flexShrink: 0 }}>
                    <button
                      onClick={() => handleFeedback(e.id, "tp")}
                      disabled={sending === e.id}
                      title="정탐 (올바른 탐지)"
                      style={{ fontSize: 10, padding: "1px 5px", background: "#166534", color: "#fff", border: "none", borderRadius: 3, cursor: "pointer" }}
                    >✓</button>
                    <button
                      onClick={() => handleFeedback(e.id, "fp")}
                      disabled={sending === e.id}
                      title="오탐 (잘못된 탐지)"
                      style={{ fontSize: 10, padding: "1px 5px", background: "#7f1d1d", color: "#fff", border: "none", borderRadius: 3, cursor: "pointer" }}
                    >✗</button>
                    <button
                      onClick={() => handleFeedback(e.id, "fn")}
                      disabled={sending === e.id}
                      title="미탐 (놓친 위험)"
                      style={{ fontSize: 10, padding: "1px 5px", background: "#78350f", color: "#fff", border: "none", borderRadius: 3, cursor: "pointer" }}
                    >?</button>
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
