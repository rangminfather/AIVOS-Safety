import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Plus, Radar, Sparkles, WandSparkles } from "lucide-react";
import Layout from "../components/Layout";
import DashboardCards from "../components/DashboardCards";
import JobList from "../components/JobList";
import { apiGet } from "../api/client";
import { createAnalysisJob, getAnalysisJobs, startJob, stopJob } from "../api/analysisJobs";
import { getVideoSources } from "../api/videoSources";
import { getProposals, type RoiProposal } from "../api/roiProposals";
import type { AnalysisJob } from "../types/analysisJob";
import type { VideoSource } from "../types/videoSource";

interface MetricsResponse {
  cpu_percent: number;
  memory_percent: number;
  gpu_percent: number | null;
  vram_percent: number | null;
  temperature: number | null;
}

interface ClearanceStatsAll {
  total_events: number;
  running_jobs: { job_id: number; job_name: string; level: string }[];
}

interface SuggestionItem {
  jobId: number;
  jobName: string;
  proposal: RoiProposal;
}

const MODEL_OPTIONS = [
  { key: "night_mode", label: "야간 모드" },
  { key: "person_focus", label: "인원 집중" },
  { key: "high_res_tile", label: "고해상도 타일" },
] as const;

function formatPercent(value: number | null | undefined) {
  if (value == null) return "N/A";
  return `${value.toFixed(1)}%`;
}

function formatTemperature(value: number | null | undefined) {
  if (value == null) return "N/A";
  return `${value.toFixed(1)}°C`;
}

function getMetricTone(value: number | null | undefined, warning = 75, danger = 90) {
  if (value == null) return "primary" as const;
  if (value >= danger) return "danger" as const;
  if (value >= warning) return "warning" as const;
  return "success" as const;
}

function getMetricStatus(value: number | null | undefined, label: string) {
  if (value == null) return `${label} 데이터 없음`;
  if (value >= 90) return "즉시 점검 필요";
  if (value >= 75) return "경계치 근접";
  return "안정 구간";
}

function levelToTone(level?: string) {
  if (level === "CONTACT") return "접촉 위험";
  if (level === "CRITICAL") return "고위험";
  if (level === "WARNING") return "주의 필요";
  return "안정";
}

export default function DashboardPage() {
  const navigate = useNavigate();
  const [jobs, setJobs] = useState<AnalysisJob[]>([]);
  const [sources, setSources] = useState<VideoSource[]>([]);
  const [metrics, setMetrics] = useState<MetricsResponse | null>(null);
  const [clearanceStats, setClearanceStats] = useState<ClearanceStatsAll | null>(null);
  const [suggestions, setSuggestions] = useState<SuggestionItem[]>([]);
  const [name, setName] = useState("");
  const [sourceId, setSourceId] = useState<number | "">("");
  const [enabledModels, setEnabledModels] = useState<string[]>([]);
  const [submitting, setSubmitting] = useState(false);

  async function loadDashboard() {
    const [jobData, sourceData, metricData, clearanceData] = await Promise.all([
      getAnalysisJobs(),
      getVideoSources(),
      apiGet<MetricsResponse>("/metrics/current"),
      apiGet<ClearanceStatsAll>("/clearance/stats/all"),
    ]);

    setJobs(jobData);
    setSources(sourceData);
    setMetrics(metricData);
    setClearanceStats(clearanceData);

    const pendingLists = await Promise.all(
      jobData.map(async (job) => {
        try {
          const proposals = await getProposals(job.id);
          return proposals
            .filter((proposal) => proposal.status === "pending")
            .map((proposal) => ({ jobId: job.id, jobName: job.name, proposal }));
        } catch {
          return [];
        }
      })
    );

    setSuggestions(
      pendingLists
        .flat()
        .sort((a, b) => b.proposal.confidence_score - a.proposal.confidence_score)
        .slice(0, 6)
    );
  }

  useEffect(() => {
    loadDashboard().catch(() => undefined);
    const timer = window.setInterval(() => {
      loadDashboard().catch(() => undefined);
    }, 8000);
    return () => window.clearInterval(timer);
  }, []);

  const sourceMap = useMemo(() => new Map(sources.map((source) => [source.id, source])), [sources]);
  const riskMap = new Map(clearanceStats?.running_jobs.map((job) => [job.job_id, job.level]) ?? []);
  const runningJobs = jobs.filter((job) => job.status === "running");
  const stoppedJobs = jobs.filter((job) => job.status === "stopped");

  const overviewCards = [
    {
      key: "cpu",
      label: "CPU",
      value: formatPercent(metrics?.cpu_percent),
      trend: metrics?.cpu_percent != null ? `최근 ${Math.round(metrics.cpu_percent / 10)}단계` : "신호 없음",
      status: getMetricStatus(metrics?.cpu_percent, "CPU"),
      tone: getMetricTone(metrics?.cpu_percent),
    },
    {
      key: "gpu",
      label: "GPU",
      value: formatPercent(metrics?.gpu_percent),
      trend: metrics?.gpu_percent != null ? `최근 ${Math.round(metrics.gpu_percent / 12)}단계` : "GPU 없음",
      status: getMetricStatus(metrics?.gpu_percent, "GPU"),
      tone: getMetricTone(metrics?.gpu_percent),
    },
    {
      key: "vram",
      label: "VRAM",
      value: formatPercent(metrics?.vram_percent),
      trend: metrics?.vram_percent != null ? `최근 ${Math.round(metrics.vram_percent / 9)}단계` : "VRAM 없음",
      status: getMetricStatus(metrics?.vram_percent, "VRAM"),
      tone: getMetricTone(metrics?.vram_percent),
    },
    {
      key: "temp",
      label: "TEMP",
      value: formatTemperature(metrics?.temperature),
      trend: metrics?.temperature != null ? `현재 ${Math.round(metrics.temperature)}도` : "센서 대기",
      status: getMetricStatus(metrics?.temperature, "온도"),
      tone: getMetricTone(metrics?.temperature, 65, 80),
    },
  ];

  const runningJobCards = runningJobs.map((job) => {
    const source = sourceMap.get(job.video_source_id);
    const selectedModels =
      job.selected_models
        ?.split(",")
        .map((item) => item.trim())
        .filter(Boolean) ?? ["object_detection"];

    return {
      job,
      sourceLabel: source ? `${source.name} · ${source.source_type.toUpperCase()}` : "미등록 소스",
      healthLabel: levelToTone(riskMap.get(job.id)),
      metrics: [
        { label: "모델 수", value: String(selectedModels.length) },
        { label: "소스", value: source?.source_type.toUpperCase() ?? "N/A" },
        {
          label: "시작 시각",
          value: job.started_at
            ? new Date(job.started_at).toLocaleTimeString("ko-KR", { hour: "2-digit", minute: "2-digit" })
            : "대기",
        },
      ],
    };
  });

  async function handleCreateJob(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (sourceId === "") return;

    setSubmitting(true);
    try {
      await createAnalysisJob({
        video_source_id: Number(sourceId),
        name,
        selected_models: ["object_detection", ...enabledModels],
      });
      setName("");
      setSourceId("");
      setEnabledModels([]);
      await loadDashboard();
    } finally {
      setSubmitting(false);
    }
  }

  function toggleModel(model: string) {
    setEnabledModels((current) =>
      current.includes(model) ? current.filter((item) => item !== model) : [...current, model]
    );
  }

  async function handleStart(jobId: number) {
    await startJob(jobId);
    await loadDashboard();
  }

  async function handleStop(jobId: number) {
    await stopJob(jobId);
    await loadDashboard();
  }

  return (
    <Layout
      title="AI 안전 관제 대시보드"
      description="실시간 자원 상태, 분석 작업 제어, ROI 제안 검토를 하나의 운영 화면에서 빠르게 처리할 수 있도록 구성했습니다."
    >
      <div className="flex flex-col gap-6">
        <section className="app-panel grid gap-6 overflow-hidden rounded-[32px] border border-blue-400/15 bg-[radial-gradient(circle_at_top_left,rgba(59,130,246,0.18),transparent_32%),linear-gradient(135deg,rgba(15,23,42,0.98),rgba(17,24,39,0.92))] p-7 lg:grid-cols-[minmax(0,1.3fr)_340px]">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-blue-300">AIVOS Control Center</p>
            <h2 className="mt-3 text-3xl font-semibold tracking-[-0.06em] text-slate-50 sm:text-4xl">
              운영자가 바로 판단할 수 있는 관제 화면
            </h2>
            <p className="mt-4 max-w-3xl text-sm leading-7 text-slate-300 sm:text-[15px]">
              현재 시스템 부하, 실행 중인 작업, 위험 이벤트, ROI 제안을 하나의 대시보드에서 확인하도록 구성했습니다.
            </p>
          </div>
          <div className="grid gap-3">
            {[
              { label: "실행 작업", value: runningJobs.length },
              { label: "누적 이벤트", value: clearanceStats?.total_events ?? 0 },
              { label: "대기 ROI", value: suggestions.length },
            ].map((item) => (
              <div key={item.label} className="rounded-3xl border border-white/10 bg-white/[0.05] p-5">
                <span className="block text-xs text-slate-500">{item.label}</span>
                <strong className="mt-2 block text-3xl font-semibold tracking-[-0.05em] text-slate-50">
                  {item.value}
                </strong>
              </div>
            ))}
          </div>
        </section>

        <section className="app-panel p-6">
          <div className="mb-5 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-500">Overview</p>
              <h2 className="mt-2 text-2xl font-semibold tracking-[-0.05em] text-slate-50">리소스 현황</h2>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="app-badge app-badge-success">실행 중 {runningJobs.length}</span>
              <span className="app-badge app-badge-warning">중지 {stoppedJobs.length}</span>
            </div>
          </div>
          <DashboardCards cards={overviewCards} />
        </section>

        <section className="app-panel p-6">
          <div className="mb-5 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-500">Job Control</p>
              <h2 className="mt-2 text-2xl font-semibold tracking-[-0.05em] text-slate-50">분석 작업 등록</h2>
            </div>
            <div className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.05] px-4 py-2 text-sm text-slate-300">
              <Radar size={14} />
              <span>경보 이벤트 {clearanceStats?.total_events ?? 0}건</span>
            </div>
          </div>

          <form className="grid gap-4 xl:grid-cols-[minmax(260px,1.2fr)_minmax(220px,1fr)_auto]" onSubmit={handleCreateJob}>
            <input
              className="app-input"
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder="작업 이름을 입력하세요"
              required
            />
            <select
              className="app-input"
              value={sourceId}
              onChange={(event) => setSourceId(event.target.value ? Number(event.target.value) : "")}
              required
            >
              <option value="">영상 소스를 선택하세요</option>
              {sources.map((source) => (
                <option key={source.id} value={source.id}>
                  {source.name} · {source.source_type.toUpperCase()}
                </option>
              ))}
            </select>
            <button type="submit" className="app-button app-button-primary h-12 px-5" disabled={submitting}>
              <Plus size={16} />
              작업 등록
            </button>
          </form>

          <div className="mt-4 flex flex-wrap gap-2">
            {MODEL_OPTIONS.map((option) => {
              const active = enabledModels.includes(option.key);
              return (
                <button
                  key={option.key}
                  type="button"
                  onClick={() => toggleModel(option.key)}
                  className={[
                    "inline-flex items-center gap-2 rounded-full border px-4 py-2 text-sm transition duration-150 ease-in-out",
                    active
                      ? "border-blue-400/30 bg-blue-500/15 text-blue-100"
                      : "border-white/10 bg-white/[0.04] text-slate-300 hover:border-blue-400/25 hover:bg-blue-500/10",
                  ].join(" ")}
                >
                  <Sparkles size={14} />
                  {option.label}
                </button>
              );
            })}
          </div>
        </section>

        <section className="app-panel p-6">
          <div className="mb-5 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-500">Active Jobs</p>
              <h2 className="mt-2 text-2xl font-semibold tracking-[-0.05em] text-slate-50">실행 작업 목록</h2>
            </div>
            <div className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.05] px-4 py-2 text-sm text-slate-300">
              <WandSparkles size={14} />
              <span>실행 중 {runningJobs.length}개 · 등록 작업 {jobs.length}개</span>
            </div>
          </div>
          {runningJobCards.length > 0 ? (
            <JobList
              jobs={runningJobCards}
              onStart={handleStart}
              onStop={handleStop}
              onPreview={() => navigate("/monitoring")}
              onRoi={() => navigate("/monitoring")}
            />
          ) : (
            <div className="rounded-3xl border border-dashed border-white/10 bg-white/[0.04] px-5 py-4 text-sm text-slate-400">
              현재 실행 중인 작업이 없습니다. 등록된 작업은 유지되며, 시작한 작업만 이 목록에 표시됩니다.
            </div>
          )}
        </section>

        <section className="app-panel p-6">
          <div className="mb-5">
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-500">AI ROI Suggestions</p>
            <h2 className="mt-2 text-2xl font-semibold tracking-[-0.05em] text-slate-50">AI ROI 제안 검토</h2>
          </div>

          <div className="flex flex-col gap-4">
            {suggestions.length === 0 ? (
              <div className="rounded-3xl border border-dashed border-white/10 bg-white/[0.04] px-5 py-4 text-sm text-slate-400">
                현재 대기 중인 ROI 제안이 없습니다.
              </div>
            ) : (
              suggestions.map(({ jobId, jobName, proposal }) => (
                <article
                  key={proposal.id}
                  className="overflow-hidden rounded-[24px] border border-white/10 bg-white/[0.04] px-5 py-5 transition duration-150 ease-in-out hover:border-blue-400/20"
                >
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                    <div>
                      <div className="text-base font-semibold text-slate-50">{jobName}</div>
                      <div className="mt-1 text-sm text-slate-400">
                        제안 #{proposal.id} · 작업 #{jobId}
                      </div>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <span className="app-badge app-badge-accent">신뢰도 {Math.round(proposal.confidence_score * 100)}%</span>
                      <span className="app-badge app-badge-neutral">프레임 {proposal.frame_count}</span>
                      <span className="app-badge app-badge-warning">포인트 {proposal.polygon_points.length}</span>
                    </div>
                  </div>
                </article>
              ))
            )}
          </div>
        </section>
      </div>
    </Layout>
  );
}
