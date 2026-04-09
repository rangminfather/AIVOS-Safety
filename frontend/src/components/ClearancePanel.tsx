import { useEffect, useState } from "react";
import { apiGet } from "../api/client";
import type { AnalysisEvent } from "../api/events";

interface Props {
  jobId: number;
  running: boolean;
}

type Level = "CONTACT" | "CRITICAL" | "WARNING" | "SAFE" | "UNKNOWN";

const LEVEL_CFG: Record<Level, { label: string; color: string; bg: string; icon: string }> = {
  CONTACT:  { label: "접촉",   color: "#ef4444", bg: "#450a0a", icon: "🔴" },
  CRITICAL: { label: "임박",   color: "#f97316", bg: "#431407", icon: "🟠" },
  WARNING:  { label: "근접",   color: "#eab308", bg: "#3b2500", icon: "🟡" },
  SAFE:     { label: "안전",   color: "#22c55e", bg: "#052e16", icon: "🟢" },
  UNKNOWN:  { label: "미감지", color: "var(--text-muted)", bg: "var(--bg-elevated)", icon: "⚪" },
};

function parseLevel(event: AnalysisEvent): Level {
  if (event.event_level === "critical") return "CONTACT";
  const msg = event.message ?? "";
  if (msg.includes("임박")) return "CRITICAL";
  if (msg.includes("근접")) return "WARNING";
  return "WARNING";
}

function fmtTime(iso: string) {
  return new Date(iso).toLocaleTimeString("ko-KR", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export default function ClearancePanel({ jobId, running }: Props) {
  const [events, setEvents] = useState<AnalysisEvent[]>([]);
  const [currentLevel, setCurrentLevel] = useState<Level>("UNKNOWN");

  useEffect(() => {
    let timer: ReturnType<typeof setInterval>;

    async function poll() {
      try {
        const data = await apiGet<AnalysisEvent[]>(
          `/events/?job_id=${jobId}&event_type=clearance&limit=5`
        );
        setEvents(data);
        if (data.length > 0) {
          setCurrentLevel(parseLevel(data[0]));
        } else {
          setCurrentLevel(running ? "SAFE" : "UNKNOWN");
        }
      } catch {
        // 무시
      }
    }

    poll();
    if (running) {
      timer = setInterval(poll, 3_000);
    }
    return () => clearInterval(timer);
  }, [jobId, running]);

  const cfg = LEVEL_CFG[currentLevel];

  return (
    <div style={{
      marginTop: 8,
      padding: "10px 14px",
      background: "var(--bg-surface)",
      border: `1px solid ${cfg.color}55`,
      borderRadius: 6,
    }}>
      {/* 헤더 + 현재 등급 배지 */}
      <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 8 }}>
        <span style={{ fontSize: 12, color: "var(--text-muted)", fontWeight: 600 }}>전차선 이격 상태</span>
        <span style={{
          padding: "3px 10px",
          borderRadius: 12,
          background: cfg.bg,
          color: cfg.color,
          fontSize: 12,
          fontWeight: 700,
          border: `1px solid ${cfg.color}88`,
          letterSpacing: "0.05em",
        }}>
          {cfg.icon} {cfg.label}
        </span>
        {running && (
          <span style={{ fontSize: 10, color: "var(--text-muted)", marginLeft: "auto" }}>3초 갱신</span>
        )}
      </div>

      {/* 이벤트 히스토리 */}
      {events.length === 0 ? (
        <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
          {running ? "식생 탐지 이벤트 없음 (안전)" : "이벤트 없음"}
        </div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 3 }}>
          {events.map((e) => {
            const lv = parseLevel(e);
            const c = LEVEL_CFG[lv];
            return (
              <div key={e.id} style={{
                display: "flex", alignItems: "center", gap: 8,
                fontSize: 12, color: "var(--text-secondary)",
              }}>
                <span style={{ color: c.color, minWidth: 28 }}>{c.icon} {c.label}</span>
                <span style={{ flex: 1, color: "var(--text-secondary)" }}>{e.message}</span>
                <span style={{ color: "var(--text-muted)", whiteSpace: "nowrap" }}>{fmtTime(e.created_at)}</span>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
