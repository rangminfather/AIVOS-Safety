/**
 * 상단 고정 자원 모니터 바
 * 2초마다 /metrics/current 폴링 → CPU / 메모리 / GPU / VRAM / 온도 표시
 */
import { useEffect, useRef, useState } from "react";

const API = "http://localhost:8000";

interface Metrics {
  cpu_percent: number;
  memory_percent: number;
  gpu_percent: number | null;
  vram_percent: number | null;
  temperature: number | null;
}

function Bar({ value, color }: { value: number; color: string }) {
  return (
    <div style={{ width: 60, height: 5, background: "var(--bg-elevated)", borderRadius: 3, overflow: "hidden" }}>
      <div style={{ width: `${Math.min(value, 100)}%`, height: "100%", background: color, borderRadius: 3, transition: "width 0.4s" }} />
    </div>
  );
}

function Stat({ label, value, unit = "%", color }: {
  label: string; value: number | null; unit?: string; color: string;
}) {
  if (value == null) return null;
  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 3, minWidth: 64 }}>
      <div style={{ fontSize: 10, color: "var(--text-muted)" }}>{label}</div>
      <Bar value={value} color={color} />
      <div style={{ fontSize: 12, fontWeight: 600, color }}>{value.toFixed(1)}{unit}</div>
    </div>
  );
}

export default function ResourceBar() {
  const [m, setM] = useState<Metrics | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  async function fetch_() {
    try {
      const res = await fetch(`${API}/metrics/current`);
      setM(await res.json());
    } catch { /* 백엔드 미실행 시 무시 */ }
  }

  useEffect(() => {
    fetch_();
    timer.current = setInterval(fetch_, 2000);
    return () => { if (timer.current) clearInterval(timer.current); };
  }, []);

  if (!m) return null;

  return (
    <div style={{
      display: "flex",
      gap: 16,
      alignItems: "center",
      padding: "8px 16px",
      background: "var(--bg-surface)",
      border: "1px solid var(--bg-elevated)",
      borderRadius: 8,
      marginBottom: 20,
      flexWrap: "wrap",
    }}>
      <span style={{ fontSize: 11, color: "var(--text-muted)", marginRight: 2 }}>⚡ 자원</span>
      <span style={{
        fontSize: 9, color: "#22c55e", fontWeight: 700,
        background: "rgba(34,197,94,0.1)",
        border: "1px solid rgba(34,197,94,0.25)",
        borderRadius: 3, padding: "1px 5px", marginRight: 8,
        letterSpacing: "0.06em",
      }}>실시간 측정</span>
      <Stat label="CPU"  value={m.cpu_percent}    color="#38bdf8" />
      <Stat label="MEM"  value={m.memory_percent}  color="#a78bfa" />
      <Stat label="GPU"  value={m.gpu_percent}     color="#34d399" />
      <Stat label="VRAM" value={m.vram_percent}    color="#fb923c" />
      <Stat label="TEMP" value={m.temperature}     unit="°C" color="#f87171" />
    </div>
  );
}
