/**
 * Step 31/32 — 스냅샷 목록 + 리포트 다운로드
 */
import { useEffect, useState } from "react";
import { apiGet } from "../api/client";

const API = "http://localhost:8000";

interface SnapshotItem {
  event_id: number;
  job_id: number;
  event_level: string | null;
  message: string | null;
  snapshot_path: string | null;
  created_at: string;
}

interface Props {
  jobId: number;
  running: boolean;
}

const LEVEL_COLOR: Record<string, string> = {
  critical: "#ef4444",
  warning:  "#f59e0b",
};

function fmtTime(iso: string) {
  return new Date(iso).toLocaleString("ko-KR", {
    month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", second: "2-digit",
  });
}

export default function SnapshotPanel({ jobId, running }: Props) {
  const [snapshots, setSnapshots] = useState<SnapshotItem[]>([]);
  const [preview, setPreview] = useState<number | null>(null); // event_id

  async function load() {
    try {
      const data = await apiGet<SnapshotItem[]>(`/snapshots/?job_id=${jobId}&limit=10`);
      setSnapshots(data);
    } catch {
      // 무시
    }
  }

  useEffect(() => {
    load();
    if (!running) return;
    const timer = setInterval(load, 15_000);
    return () => clearInterval(timer);
  }, [jobId, running]);

  return (
    <div style={{
      marginTop: 8, padding: "10px 14px",
      background: "var(--bg-surface)", border: "1px solid var(--bg-elevated)", borderRadius: 6,
    }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
        <span style={{ fontSize: 12, color: "var(--text-muted)", fontWeight: 600 }}>위험 스냅샷</span>
        {snapshots.length > 0 && (
          <span style={{ fontSize: 11, color: "var(--text-muted)" }}>{snapshots.length}건</span>
        )}

        {/* Step 32 — CSV 리포트 다운로드 */}
        <div style={{ marginLeft: "auto", display: "flex", gap: 6 }}>
          <a
            href={`${API}/report/${jobId}/csv`}
            download
            style={{
              fontSize: 11, padding: "3px 9px", borderRadius: 4,
              background: "var(--bg-elevated)", color: "var(--text-secondary)",
              border: "1px solid #334155", textDecoration: "none",
              cursor: "pointer",
            }}
          >
            📥 이벤트 CSV
          </a>
          <a
            href={`${API}/report/${jobId}/summary`}
            target="_blank"
            rel="noreferrer"
            style={{
              fontSize: 11, padding: "3px 9px", borderRadius: 4,
              background: "var(--bg-elevated)", color: "var(--text-secondary)",
              border: "1px solid #334155", textDecoration: "none",
              cursor: "pointer",
            }}
          >
            📊 요약 보기
          </a>
        </div>
      </div>

      {/* 스냅샷 목록 */}
      {snapshots.length === 0 ? (
        <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
          {running ? "CONTACT/CRITICAL 발생 시 자동 저장됩니다" : "스냅샷 없음"}
        </div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
          {snapshots.map((s) => (
            <div key={s.event_id}>
              <div
                style={{
                  display: "flex", alignItems: "center", gap: 8,
                  fontSize: 12, padding: "4px 0",
                  cursor: "pointer",
                }}
                onClick={() => setPreview(preview === s.event_id ? null : s.event_id)}
              >
                <span style={{
                  color: LEVEL_COLOR[s.event_level ?? "warning"] ?? "#f59e0b",
                  minWidth: 12,
                }}>
                  {s.event_level === "critical" ? "🔴" : "🟠"}
                </span>
                <span style={{ flex: 1, color: "var(--text-secondary)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                  {s.message}
                </span>
                <span style={{ color: "var(--text-muted)", whiteSpace: "nowrap" }}>
                  {fmtTime(s.created_at)}
                </span>
                <span style={{ color: "#38bdf8", fontSize: 11 }}>
                  {preview === s.event_id ? "▲" : "▼"}
                </span>
              </div>

              {/* 이미지 미리보기 */}
              {preview === s.event_id && (
                <div style={{ marginBottom: 6 }}>
                  <img
                    src={`${API}/snapshots/${s.event_id}/image`}
                    alt={`snapshot-${s.event_id}`}
                    style={{
                      width: "100%", maxWidth: 480, borderRadius: 4,
                      border: "1px solid #334155", display: "block",
                    }}
                    onError={(e) => { (e.target as HTMLImageElement).style.display = "none"; }}
                  />
                  <a
                    href={`${API}/snapshots/${s.event_id}/image`}
                    download
                    style={{ fontSize: 11, color: "#38bdf8", textDecoration: "none" }}
                  >
                    ⬇ 이미지 저장
                  </a>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
