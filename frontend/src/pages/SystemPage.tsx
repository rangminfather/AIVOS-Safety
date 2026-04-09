import { useEffect, useRef, useState } from "react";
import Layout from "../components/Layout";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, Legend, ResponsiveContainer,
} from "recharts";

const API = "http://localhost:8000";
const REFRESH_MS = 2000;
const MAX_POINTS = 60; // 차트에 보여줄 최대 포인트 수

interface Metric {
  time: string;
  cpu: number;
  mem: number;
  gpu: number | null;
  vram: number | null;
  temp: number | null;
}

function GaugeBadge({ label, value, unit = "%", color }: {
  label: string; value: number | null; unit?: string; color: string;
}) {
  return (
    <div style={{
      padding: "12px 16px", border: `1px solid ${color}44`,
      borderRadius: 8, background: "var(--bg-surface)", textAlign: "center", minWidth: 110,
    }}>
      <div style={{ fontSize: 11, color: "var(--text-secondary)", marginBottom: 4 }}>{label}</div>
      <div style={{ fontSize: 28, fontWeight: 700, color }}>
        {value != null ? value.toFixed(1) : "—"}
      </div>
      <div style={{ fontSize: 11, color: "var(--text-muted)" }}>{unit}</div>
    </div>
  );
}

export default function SystemPage() {
  const [history, setHistory] = useState<Metric[]>([]);
  const [current, setCurrent] = useState<Metric | null>(null);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  async function fetchCurrent() {
    try {
      const res = await fetch(`${API}/metrics/current`);
      const d = await res.json();
      const now = new Date().toLocaleTimeString();
      const point: Metric = {
        time: now,
        cpu: d.cpu_percent ?? 0,
        mem: d.memory_percent ?? 0,
        gpu: d.gpu_percent,
        vram: d.vram_percent,
        temp: d.temperature,
      };
      setCurrent(point);
      setHistory((prev) => {
        const next = [...prev, point];
        return next.length > MAX_POINTS ? next.slice(-MAX_POINTS) : next;
      });
    } catch {
      // 무시
    }
  }

  useEffect(() => {
    fetchCurrent();
    timerRef.current = setInterval(fetchCurrent, REFRESH_MS);
    return () => { if (timerRef.current) clearInterval(timerRef.current); };
  }, []);

  const hasGpu = current?.gpu != null;

  return (
    <Layout title="시스템 모니터링" description="서버 상태, AI 모델 로딩 현황, GPU 사용량을 확인합니다. 시스템 이상 발생 시 이 페이지에서 진단하세요.">

      {/* 게이지 배지 */}
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap", marginBottom: 24 }}>
        <GaugeBadge label="CPU" value={current?.cpu ?? null} color="#38bdf8" />
        <GaugeBadge label="메모리" value={current?.mem ?? null} color="#a78bfa" />
        {hasGpu && <GaugeBadge label="GPU" value={current?.gpu ?? null} color="#34d399" />}
        {hasGpu && <GaugeBadge label="VRAM" value={current?.vram ?? null} color="#fb923c" />}
        {hasGpu && <GaugeBadge label="GPU 온도" value={current?.temp ?? null} unit="°C" color="#f87171" />}
      </div>

      {/* 시계열 차트 — CPU / 메모리 */}
      <div style={{ marginBottom: 24 }}>
        <div style={{ fontWeight: 600, marginBottom: 8, color: "var(--text-secondary)", fontSize: 13 }}>
          CPU / 메모리 사용률 (%)
        </div>
        <ResponsiveContainer width="100%" height={200}>
          <LineChart data={history} margin={{ top: 4, right: 8, left: -20, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.1)" />
            <XAxis dataKey="time" tick={{ fontSize: 10, fill: "var(--text-muted)" }} interval="preserveStartEnd" />
            <YAxis domain={[0, 100]} tick={{ fontSize: 10, fill: "var(--text-muted)" }} />
            <Tooltip contentStyle={{ background: "var(--bg-surface)", border: "1px solid #334155", fontSize: 12 }} />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            <Line type="monotone" dataKey="cpu" name="CPU %" stroke="#38bdf8" dot={false} strokeWidth={2} isAnimationActive={false} />
            <Line type="monotone" dataKey="mem" name="메모리 %" stroke="#a78bfa" dot={false} strokeWidth={2} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>

      {/* 시계열 차트 — GPU / VRAM */}
      {hasGpu && (
        <div style={{ marginBottom: 24 }}>
          <div style={{ fontWeight: 600, marginBottom: 8, color: "var(--text-secondary)", fontSize: 13 }}>
            GPU / VRAM 사용률 (%)
          </div>
          <ResponsiveContainer width="100%" height={200}>
            <LineChart data={history} margin={{ top: 4, right: 8, left: -20, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.1)" />
              <XAxis dataKey="time" tick={{ fontSize: 10, fill: "var(--text-muted)" }} interval="preserveStartEnd" />
              <YAxis domain={[0, 100]} tick={{ fontSize: 10, fill: "var(--text-muted)" }} />
              <Tooltip contentStyle={{ background: "var(--bg-surface)", border: "1px solid #334155", fontSize: 12 }} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Line type="monotone" dataKey="gpu" name="GPU %" stroke="#34d399" dot={false} strokeWidth={2} isAnimationActive={false} />
              <Line type="monotone" dataKey="vram" name="VRAM %" stroke="#fb923c" dot={false} strokeWidth={2} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* GPU 온도 차트 */}
      {hasGpu && (
        <div>
          <div style={{ fontWeight: 600, marginBottom: 8, color: "var(--text-secondary)", fontSize: 13 }}>
            GPU 온도 (°C)
          </div>
          <ResponsiveContainer width="100%" height={160}>
            <LineChart data={history} margin={{ top: 4, right: 8, left: -20, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.1)" />
              <XAxis dataKey="time" tick={{ fontSize: 10, fill: "var(--text-muted)" }} interval="preserveStartEnd" />
              <YAxis domain={[0, 100]} tick={{ fontSize: 10, fill: "var(--text-muted)" }} />
              <Tooltip contentStyle={{ background: "var(--bg-surface)", border: "1px solid #334155", fontSize: 12 }} />
              <Line type="monotone" dataKey="temp" name="온도 °C" stroke="#f87171" dot={false} strokeWidth={2} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </Layout>
  );
}
