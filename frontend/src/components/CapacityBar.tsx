import { useEffect, useRef, useState } from "react";
import { AlertTriangle, CheckCircle2, Gauge, Layers3, ShieldAlert } from "lucide-react";
import { apiGet } from "../api/client";

interface CapacityData {
  server_specs: {
    cpu_cores: number;
    total_ram_mb: number;
    total_vram_mb: number | null;
    gpu_name: string | null;
  };
  running_channels: number;
  max_additional: number;
  bottleneck: string;
  current_usage: {
    gpu_percent: number;
    vram_mb: number;
    cpu_percent: number;
  };
  per_channel_cost: {
    gpu_percent: number;
    vram_mb: number;
    cpu_percent: number;
  };
}

type LoadStage = {
  label: string;
  description: string;
  color: string;
  bg: string;
  border: string;
  Icon: typeof CheckCircle2;
};

const BOTTLENECK_LABEL: Record<string, string> = {
  VRAM: "VRAM",
  GPU: "GPU",
  CPU: "CPU",
  없음: "없음",
};

function clamp(value: number, min = 0, max = 100) {
  return Math.min(max, Math.max(min, value));
}

function getLoadStage(score: number): LoadStage {
  if (score >= 90) {
    return {
      label: "포화",
      description: "즉시 부하 분산이 필요한 상태입니다.",
      color: "#fca5a5",
      bg: "rgba(239,68,68,0.14)",
      border: "rgba(239,68,68,0.28)",
      Icon: ShieldAlert,
    };
  }
  if (score >= 75) {
    return {
      label: "높음",
      description: "추가 작업 등록 전에 자원 여유를 확인해야 합니다.",
      color: "#fdba74",
      bg: "rgba(245,158,11,0.14)",
      border: "rgba(245,158,11,0.28)",
      Icon: AlertTriangle,
    };
  }
  if (score >= 50) {
    return {
      label: "보통",
      description: "운영은 가능하지만 피크 시간대 모니터링이 필요합니다.",
      color: "#93c5fd",
      bg: "rgba(59,130,246,0.14)",
      border: "rgba(59,130,246,0.28)",
      Icon: Gauge,
    };
  }
  return {
    label: "여유",
    description: "추가 작업을 수용할 수 있는 상태입니다.",
    color: "#86efac",
    bg: "rgba(34,197,94,0.14)",
    border: "rgba(34,197,94,0.28)",
    Icon: CheckCircle2,
  };
}

export default function CapacityBar() {
  const [data, setData] = useState<CapacityData | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  async function load() {
    try {
      const response = await apiGet<CapacityData>("/capacity/");
      setData(response);
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    load();
    timer.current = setInterval(load, 5000);
    return () => {
      if (timer.current) clearInterval(timer.current);
    };
  }, []);

  if (!data) return null;

  const totalPossible = data.running_channels + data.max_additional;
  const channelUsagePct = totalPossible > 0 ? (data.running_channels / totalPossible) * 100 : 0;
  const vramUsagePct =
    data.server_specs.total_vram_mb && data.server_specs.total_vram_mb > 0
      ? (data.current_usage.vram_mb / data.server_specs.total_vram_mb) * 100
      : 0;

  const overallScore = clamp(
    Math.max(
      channelUsagePct,
      data.current_usage.gpu_percent,
      data.current_usage.cpu_percent,
      vramUsagePct
    )
  );

  const loadStage = getLoadStage(overallScore);
  const BottleneckIcon = loadStage.Icon;
  const bottleneckLabel = BOTTLENECK_LABEL[data.bottleneck] ?? data.bottleneck;

  return (
    <section
      style={{
        marginBottom: 16,
        padding: 20,
        borderRadius: 20,
        border: "1px solid rgba(148,163,184,0.12)",
        background: "linear-gradient(180deg, rgba(15,23,42,0.88), rgba(15,23,42,0.72))",
        boxShadow: "0 20px 40px rgba(2,6,23,0.18)",
      }}
    >
      <div
        style={{
          display: "flex",
          alignItems: "flex-start",
          justifyContent: "space-between",
          gap: 16,
          flexWrap: "wrap",
          marginBottom: 16,
        }}
      >
        <div>
          <div
            style={{
              fontSize: 11,
              fontWeight: 700,
              letterSpacing: "0.16em",
              textTransform: "uppercase",
              color: "#64748b",
              marginBottom: 8,
            }}
          >
            Resource Allocation
          </div>
          <div style={{ fontSize: 24, fontWeight: 700, letterSpacing: "-0.04em", color: "#f8fafc" }}>
            자원 할당 현황
          </div>
        </div>

        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 10,
            padding: "12px 16px",
            borderRadius: 16,
            border: `1px solid ${loadStage.border}`,
            background: loadStage.bg,
            minWidth: 280,
          }}
        >
          <span
            style={{
              display: "grid",
              placeItems: "center",
              width: 36,
              height: 36,
              borderRadius: 12,
              background: "rgba(255,255,255,0.04)",
              color: loadStage.color,
            }}
          >
            <BottleneckIcon size={18} />
          </span>
          <div>
            <div style={{ fontSize: 12, color: "#94a3b8", marginBottom: 4 }}>운영 여유도</div>
            <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
              <strong style={{ fontSize: 16, color: loadStage.color }}>{loadStage.label}</strong>
              <span style={{ fontSize: 12, color: "#cbd5e1" }}>{overallScore.toFixed(0)}%</span>
            </div>
            <div style={{ fontSize: 12, color: "#cbd5e1" }}>{loadStage.description}</div>
          </div>
        </div>
      </div>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))",
          gap: 12,
          marginBottom: 16,
        }}
      >
        <div style={{ padding: 14, borderRadius: 16, background: "rgba(255,255,255,0.04)", border: "1px solid rgba(148,163,184,0.08)" }}>
          <div style={{ fontSize: 12, color: "#64748b", marginBottom: 8 }}>채널 점유율</div>
          <div style={{ fontSize: 22, fontWeight: 700, color: "#f8fafc" }}>{channelUsagePct.toFixed(0)}%</div>
          <div style={{ fontSize: 12, color: "#94a3b8", marginTop: 6 }}>
            {data.running_channels} / 최대 {totalPossible} 채널
          </div>
        </div>

        <div style={{ padding: 14, borderRadius: 16, background: "rgba(255,255,255,0.04)", border: "1px solid rgba(148,163,184,0.08)" }}>
          <div style={{ fontSize: 12, color: "#64748b", marginBottom: 8 }}>추가 가능 채널</div>
          <div style={{ fontSize: 22, fontWeight: 700, color: data.max_additional > 0 ? "#86efac" : "#fca5a5" }}>
            +{data.max_additional}
          </div>
          <div style={{ fontSize: 12, color: "#94a3b8", marginTop: 6 }}>현재 자원 기준 즉시 확장 가능 수량</div>
        </div>

        <div style={{ padding: 14, borderRadius: 16, background: "rgba(255,255,255,0.04)", border: "1px solid rgba(148,163,184,0.08)" }}>
          <div style={{ fontSize: 12, color: "#64748b", marginBottom: 8 }}>병목 자원</div>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <Layers3 size={16} color={loadStage.color} />
            <div style={{ fontSize: 22, fontWeight: 700, color: "#f8fafc" }}>{bottleneckLabel}</div>
          </div>
          <div style={{ fontSize: 12, color: "#94a3b8", marginTop: 6 }}>현재 확장성에 가장 크게 영향을 주는 자원</div>
        </div>
      </div>

      {/* 예상 자원 할당량 섹션 헤더 */}
      <div style={{
        display: "flex", alignItems: "center", gap: 8,
        marginBottom: 10,
      }}>
        <span style={{ fontSize: 11, fontWeight: 700, color: "#64748b",
          letterSpacing: "0.1em", textTransform: "uppercase" }}>
          채널별 예약 자원
        </span>
        <span style={{
          fontSize: 10, color: "#475569",
          background: "rgba(148,163,184,0.08)",
          border: "1px solid rgba(148,163,184,0.15)",
          borderRadius: 4, padding: "1px 7px",
        }}>
          실행 채널 수 × 채널당 예상 소비량 (위 실측값과 다를 수 있음)
        </span>
      </div>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))",
          gap: 12,
          marginBottom: 14,
        }}
      >
        {[
          { label: "GPU", value: data.current_usage.gpu_percent, color: "#34d399" },
          { label: "CPU", value: data.current_usage.cpu_percent, color: "#60a5fa" },
          ...(data.server_specs.total_vram_mb
            ? [{ label: "VRAM", value: vramUsagePct, color: "#fb923c" }]
            : []),
        ].map((item) => (
          <div
            key={item.label}
            style={{
              padding: 14,
              borderRadius: 16,
              background: "rgba(255,255,255,0.03)",
              border: "1px solid rgba(148,163,184,0.08)",
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
              <div>
                <span style={{ fontSize: 12, color: "#94a3b8" }}>{item.label}</span>
                <div style={{ fontSize: 10, color: "#475569", marginTop: 1 }}>예약됨</div>
              </div>
              <strong style={{ fontSize: 13, color: item.color }}>{item.value.toFixed(0)}%</strong>
            </div>
            <div
              style={{
                height: 8,
                borderRadius: 999,
                overflow: "hidden",
                background: "rgba(148,163,184,0.10)",
                marginTop: 6,
              }}
            >
              <div
                style={{
                  width: `${clamp(item.value)}%`,
                  height: "100%",
                  borderRadius: 999,
                  background: item.color,
                  transition: "width 0.25s ease-in-out",
                }}
              />
            </div>
          </div>
        ))}
      </div>

      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 12,
          flexWrap: "wrap",
          paddingTop: 12,
          borderTop: "1px solid rgba(148,163,184,0.10)",
        }}
      >
        <div style={{ fontSize: 12, color: "#94a3b8" }}>
          채널당 예상 사용량: GPU {data.per_channel_cost.gpu_percent}% · VRAM {data.per_channel_cost.vram_mb}MB · CPU{" "}
          {data.per_channel_cost.cpu_percent}%
        </div>
        {data.server_specs.gpu_name ? (
          <div style={{ fontSize: 12, color: "#64748b" }}>{data.server_specs.gpu_name}</div>
        ) : null}
      </div>
    </section>
  );
}
