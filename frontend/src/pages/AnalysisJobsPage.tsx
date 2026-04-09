import { useEffect, useMemo, useState } from "react";
import {
  CheckCircle2,
  Eye,
  EyeOff,
  LayoutGrid,
  LoaderCircle,
  PlayCircle,
  Plus,
  Search,
  Square,
  Trash2,
  Upload,
  Wifi,
  X,
} from "lucide-react";
import Layout from "../components/Layout";
import ResourceBar from "../components/ResourceBar";
import CapacityBar from "../components/CapacityBar";
import VideoStream from "../components/VideoStream";
import { apiGet, apiPatch } from "../api/client";
import { createAnalysisJob, deleteJob, getAnalysisJobs, startJob, stopJob } from "../api/analysisJobs";
import { createVideoSource, getVideoSources } from "../api/videoSources";
import type { AnalysisJob } from "../types/analysisJob";
import type { VideoSource } from "../types/videoSource";

type GridLayout = "1x1" | "2x1" | "2x2" | "3x2" | "4x2" | "4x4";
type SourceMode = "upload" | "rtsp_auto" | "rtsp_direct";
type ClearanceLevel = "CONTACT" | "CRITICAL" | "WARNING" | "SAFE" | "UNKNOWN";

interface AnalysisJobsPageProps {
  monitorShowsAllJobs?: boolean;
}

interface QuickAnalyzeResult {
  detected_tags: string[];
  scene_type: string;
  suggested_models: string[];
  sample_count: number;
}

interface CameraProbeResult {
  open_rtsp_ports: number[];
  open_http_ports: number[];
  manufacturer: string;
  web_ui_url?: string | null;
  working_urls: string[];
  candidate_urls?: string[];
  recommended_rtsp_url?: string | null;
  recommended_web_urls?: string[];
  diagnostics?: string[];
  tried_count: number;
  elapsed_sec: number;
}

interface UploadLibraryItem {
  filename: string;
  path: string;
  size_mb: number;
  registered: boolean;
  source_id?: number | null;
  source_name?: string | null;
}

const API_BASE = "http://localhost:8000";

const MODELS = [
  ["object_detection", "객체 탐지"],
  ["person_focus", "인원 집중"],
  ["night_mode", "야간 모드"],
  ["high_res_tile", "고해상도 타일"],
  ["catenary", "전차선"],
  ["vegetation", "식생"],
  ["rock_tree", "낙석·수목"],
] as const;

const LAYOUTS = [
  { key: "1x1", label: "1분할", cols: 1, max: 1 },
  { key: "2x1", label: "2분할", cols: 2, max: 2 },
  { key: "2x2", label: "4분할", cols: 2, max: 4 },
  { key: "3x2", label: "6분할", cols: 3, max: 6 },
  { key: "4x2", label: "8분할", cols: 4, max: 8 },
  { key: "4x4", label: "16분할", cols: 4, max: 16 },
] as const;

const LEVEL_META: Record<ClearanceLevel, { label: string; color: string; bg: string }> = {
  CONTACT: { label: "접촉", color: "#ef4444", bg: "rgba(239,68,68,0.16)" },
  CRITICAL: { label: "위험", color: "#f97316", bg: "rgba(249,115,22,0.16)" },
  WARNING: { label: "주의", color: "#eab308", bg: "rgba(234,179,8,0.16)" },
  SAFE: { label: "안전", color: "#22c55e", bg: "rgba(34,197,94,0.16)" },
  UNKNOWN: { label: "미확인", color: "#94a3b8", bg: "rgba(148,163,184,0.14)" },
};

const SOURCE_MODE_OPTIONS = [
  { key: "upload" as const, label: "파일 업로드", icon: Upload },
  { key: "rtsp_auto" as const, label: "RTSP 자동 등록", icon: Search },
  { key: "rtsp_direct" as const, label: "RTSP 직접 입력", icon: Wifi },
];

function parseJsonList(value?: string | null): string[] {
  if (!value) return [];
  try {
    const parsed = JSON.parse(value);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function buildFallbackWizard(sceneType: string): QuickAnalyzeResult {
  return {
    detected_tags: [],
    scene_type: sceneType,
    suggested_models: ["object_detection"],
    sample_count: 0,
  };
}

function StatusBadge({ status }: { status: string }) {
  const cls =
    status === "running"
      ? "app-badge app-badge-success"
      : status === "stopped"
        ? "app-badge app-badge-warning"
        : "app-badge app-badge-neutral";
  const label = status === "running" ? "실행 중" : status === "stopped" ? "중지" : "대기";
  return <span className={cls}>{label}</span>;
}

export default function AnalysisJobsPage({ monitorShowsAllJobs = false }: AnalysisJobsPageProps) {
  const [layout, setLayout] = useState<GridLayout>("4x2");
  const [sourceMode, setSourceMode] = useState<SourceMode>("upload");
  const [jobs, setJobs] = useState<AnalysisJob[]>([]);
  const [sources, setSources] = useState<VideoSource[]>([]);
  const [levels, setLevels] = useState<Record<number, ClearanceLevel>>({});
  const [selectedModels, setSelectedModels] = useState<string[]>(["object_detection"]);
  const [pendingSource, setPendingSource] = useState<VideoSource | null>(null);
  const [wizard, setWizard] = useState<QuickAnalyzeResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadName, setUploadName] = useState("");
  const [uploadLibrary, setUploadLibrary] = useState<UploadLibraryItem[]>([]);
  const [probeName, setProbeName] = useState("");
  const [probeIp, setProbeIp] = useState("");
  const [probeUser, setProbeUser] = useState("");
  const [probePassword, setProbePassword] = useState("");
  const [probeResult, setProbeResult] = useState<CameraProbeResult | null>(null);
  const [selectedProbeUrl, setSelectedProbeUrl] = useState("");
  const [directName, setDirectName] = useState("");
  const [directRtsp, setDirectRtsp] = useState("");
  const [composerOpen, setComposerOpen] = useState(false);
  const [showProbePassword, setShowProbePassword] = useState(false);

  async function load() {
    const [jobData, sourceData] = await Promise.all([getAnalysisJobs(), getVideoSources()]);
    setJobs(jobData);
    setSources(sourceData);
  }

  async function loadUploadLibrary() {
    const res = await fetch(`${API_BASE}/upload/list`);
    if (!res.ok) throw new Error(await res.text());
    setUploadLibrary((await res.json()) as UploadLibraryItem[]);
  }

  async function pollLevels() {
    try {
      const res = await apiGet<{ running_jobs: { job_id: number; level: string }[] }>("/clearance/stats/all");
      const next: Record<number, ClearanceLevel> = {};
      for (const item of res.running_jobs) next[item.job_id] = item.level as ClearanceLevel;
      setLevels(next);
    } catch {
      setLevels({});
    }
  }

  async function analyzeSource(source: VideoSource) {
    const controller = new AbortController();
    const tid = setTimeout(() => controller.abort(), 90_000);
    try {
      const res = await fetch(`${API_BASE}/video-sources/${source.id}/quick-analyze`, { signal: controller.signal });
      if (!res.ok) throw new Error(`분석 요청 실패 (${res.status})`);
      const result = (await res.json()) as QuickAnalyzeResult;
      setComposerOpen(true);
      setPendingSource(source);
      setWizard(result);
      setSelectedModels(result.suggested_models.length > 0 ? result.suggested_models : ["object_detection"]);
    } finally {
      clearTimeout(tid);
    }
  }

  useEffect(() => {
    load().catch(() => undefined);
    loadUploadLibrary().catch(() => undefined);
    pollLevels().catch(() => undefined);
    const timer = window.setInterval(() => {
      load().catch(() => undefined);
      loadUploadLibrary().catch(() => undefined);
      pollLevels().catch(() => undefined);
    }, 4000);
    return () => window.clearInterval(timer);
  }, []);

  const sourceMap = useMemo(() => new Map(sources.map((source) => [source.id, source])), [sources]);
  const runningJobs = jobs.filter((job) => job.status === "running");
  const monitorJobs = monitorShowsAllJobs ? jobs : runningJobs;
  const layoutConfig = LAYOUTS.find((item) => item.key === layout)!;
  const visibleJobs = [...monitorJobs].slice(0, layoutConfig.max);

  function toggleModel(modelId: string) {
    setSelectedModels((prev) => (prev.includes(modelId) ? prev.filter((item) => item !== modelId) : [...prev, modelId]));
  }

  async function uploadVideo() {
    if (!uploadFile) throw new Error("업로드할 영상 파일을 선택해 주세요.");
    const form = new FormData();
    form.append("file", uploadFile);
    const res = await fetch(`${API_BASE}/upload/video`, { method: "POST", body: form });
    if (!res.ok) throw new Error(await res.text());
    return (await res.json()) as VideoSource;
  }

  async function handleUploadRegister() {
    setError(null);
    setBusy("upload");
    try {
      const source = await uploadVideo();
      if (uploadName.trim()) source.name = uploadName.trim();
      await load();
      await loadUploadLibrary();
      try {
        await analyzeSource(source);
      } catch {
        setComposerOpen(true);
        setPendingSource(source);
        setWizard(buildFallbackWizard("업로드 영상 소스"));
        setSelectedModels(["object_detection"]);
        setError("파일은 등록했지만 자동 분석 추천은 실패했습니다. 기본 모델로 계속 진행할 수 있습니다.");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "파일 업로드에 실패했습니다.");
    } finally {
      setBusy(null);
    }
  }

  async function handleScanUploads() {
    setError(null);
    setBusy("scan-uploads");
    try {
      const res = await fetch(`${API_BASE}/upload/scan`, { method: "POST" });
      if (!res.ok) throw new Error(await res.text());
      await load();
      await loadUploadLibrary();
    } catch (err) {
      setError(err instanceof Error ? err.message : "기본 영상 스캔에 실패했습니다.");
    } finally {
      setBusy(null);
    }
  }

  async function scanUploadsSilently() {
    try {
      await fetch(`${API_BASE}/upload/scan`, { method: "POST" });
      await loadUploadLibrary();
      await load();
    } catch {
      // ignore
    }
  }

  async function handleOpenUploadSource(item: UploadLibraryItem) {
    setError(null);
    setBusy("open-library");
    try {
      let sourceId = item.source_id ?? null;
      if (!sourceId) {
        const scanRes = await fetch(`${API_BASE}/upload/scan`, { method: "POST" });
        if (!scanRes.ok) throw new Error(await scanRes.text());
        const listRes = await fetch(`${API_BASE}/upload/list`);
        if (!listRes.ok) throw new Error(await listRes.text());
        const nextItems = (await listRes.json()) as UploadLibraryItem[];
        setUploadLibrary(nextItems);
        sourceId = nextItems.find((entry) => entry.path === item.path)?.source_id ?? null;
      }
      if (!sourceId) throw new Error("영상 소스 등록 정보를 찾지 못했습니다.");
      const latestSources = await getVideoSources();
      setSources(latestSources);
      const source = latestSources.find((entry) => entry.id === sourceId);
      if (!source) throw new Error("등록된 영상 소스를 불러오지 못했습니다.");
      await analyzeSource(source);
    } catch (err) {
      setError(err instanceof Error ? err.message : "기본 영상을 여는 데 실패했습니다.");
    } finally {
      setBusy(null);
    }
  }

  async function handleProbe() {
    if (!probeIp.trim() || !probeUser.trim() || !probePassword.trim()) {
      setError("IP, 계정, 비밀번호를 입력해 주세요.");
      return;
    }
    setError(null);
    setBusy("probe");
    try {
      const res = await fetch(`${API_BASE}/camera/probe`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ip: probeIp.trim(), username: probeUser.trim(), password: probePassword }),
      });
      if (!res.ok) throw new Error(await res.text());
      const result = (await res.json()) as CameraProbeResult;
      setProbeResult(result);
      setSelectedProbeUrl(result.recommended_rtsp_url ?? result.working_urls[0] ?? result.candidate_urls?.[0] ?? "");
    } catch (err) {
      setError(err instanceof Error ? err.message : "카메라 탐색에 실패했습니다.");
    } finally {
      setBusy(null);
    }
  }

  async function handleRegisterProbeResult() {
    if (!selectedProbeUrl) {
      setError("등록할 RTSP 주소를 선택해 주세요.");
      return;
    }
    setError(null);
    setBusy("probe-register");
    try {
      const source = await createVideoSource({
        name: probeName.trim() || `카메라 ${probeIp.trim()}`,
        source_type: "rtsp",
        rtsp_url: selectedProbeUrl,
        description: probeResult?.manufacturer ? `${probeResult.manufacturer} 자동 탐색` : "자동 등록",
      });
      await load();
      setProbeResult(null);
      try {
        await analyzeSource(source);
      } catch {
        setComposerOpen(true);
        setPendingSource(source);
        setWizard(buildFallbackWizard("실시간 CCTV 소스"));
        setSelectedModels(["object_detection"]);
        setError("카메라는 등록했지만 자동 분석 추천은 실패했습니다. 기본 모델로 계속 진행할 수 있습니다.");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "카메라 등록에 실패했습니다.");
    } finally {
      setBusy(null);
    }
  }

  async function handleDirectRegister() {
    if (!directName.trim() || !directRtsp.trim()) {
      setError("카메라 이름과 RTSP 주소를 입력해 주세요.");
      return;
    }
    setError(null);
    setBusy("direct");
    try {
      const source = await createVideoSource({
        name: directName.trim(),
        source_type: "rtsp",
        rtsp_url: directRtsp.trim(),
        description: "수동 등록",
      });
      await load();
      try {
        await analyzeSource(source);
      } catch {
        setComposerOpen(true);
        setPendingSource(source);
        setWizard(buildFallbackWizard("실시간 CCTV 소스"));
        setSelectedModels(["object_detection"]);
        setError("카메라는 등록했지만 자동 분석 추천은 실패했습니다. 기본 모델로 계속 진행할 수 있습니다.");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "RTSP 등록에 실패했습니다.");
    } finally {
      setBusy(null);
    }
  }

  async function handleCreateJob(startAfterCreate: boolean) {
    if (!pendingSource) {
      setError("먼저 소스를 등록해 주세요.");
      return;
    }
    if (selectedModels.length === 0) {
      setError("모델을 하나 이상 선택해 주세요.");
      return;
    }
    setError(null);
    setBusy("create");
    try {
      const job = await createAnalysisJob({
        video_source_id: pendingSource.id,
        name: pendingSource.name,
        selected_models: selectedModels,
        recommended_models: wizard?.suggested_models ?? selectedModels,
      });
      await apiPatch(`/analysis-jobs/${job.id}/models`, {
        models: selectedModels,
        tags: wizard?.detected_tags ?? [],
      });
      if (startAfterCreate) await startJob(job.id);
      await load();
      await pollLevels();
      setPendingSource(null);
      setWizard(null);
      setUploadFile(null);
      setUploadName("");
      setProbeName("");
      setProbeIp("");
      setProbeUser("");
      setProbePassword("");
      setProbeResult(null);
      setSelectedProbeUrl("");
      setDirectName("");
      setDirectRtsp("");
      setComposerOpen(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "작업 생성에 실패했습니다.");
    } finally {
      setBusy(null);
    }
  }

  async function handleStart(jobId: number) {
    await startJob(jobId);
    await load();
    await pollLevels();
  }

  async function handleStop(jobId: number) {
    await stopJob(jobId);
    await load();
    await pollLevels();
  }

  async function handleDelete(jobId: number) {
    await deleteJob(jobId);
    await load();
    await pollLevels();
  }

  function openComposer() {
    setSourceMode("upload");
    setComposerOpen(true);
  }

  useEffect(() => {
    if (composerOpen && sourceMode === "upload") {
      scanUploadsSilently().catch(() => undefined);
    }
  }, [composerOpen, sourceMode]);

  return (
    <Layout
      title="모니터링"
      description="실시간 모니터링, 파일 업로드, RTSP 자동 등록, RTSP 직접 입력, 자동 분석 추천, 작업 생성과 시작·중지·삭제를 한 화면에서 처리합니다."
    >
      <ResourceBar />
      <CapacityBar />

      {error ? (
        <div className="mb-5 rounded-3xl border border-rose-400/25 bg-rose-500/10 px-5 py-4 text-sm text-rose-100">
          {error}
        </div>
      ) : null}

      <div className="flex flex-col gap-6">
        <section className="app-panel p-6">
          <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-500">Monitor</p>
              <h2 className="mt-2 text-2xl font-semibold tracking-[-0.05em] text-slate-50">실시간 모니터링</h2>
            </div>
            <div className="text-sm text-slate-400">
              등록 {jobs.length}개 · 실행 {runningJobs.length}개 · 현재 화면 {Math.min(layoutConfig.max, monitorJobs.length)}개
            </div>
          </div>

          <div className="mb-5 flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.05] px-4 py-2 text-sm text-slate-300">
              <LayoutGrid size={14} /> 화면 분할
            </span>
            {LAYOUTS.map((option) => (
              <button
                key={option.key}
                type="button"
                onClick={() => setLayout(option.key)}
                className={[
                  "rounded-full border px-4 py-2 text-sm transition duration-150 ease-in-out",
                  layout === option.key
                    ? "border-blue-400/30 bg-blue-500/15 text-blue-100"
                    : "border-white/10 bg-white/[0.04] text-slate-300 hover:border-blue-400/25 hover:bg-blue-500/10",
                ].join(" ")}
              >
                {option.label}
              </button>
            ))}
          </div>

          <div className="grid auto-rows-[1fr] gap-4" style={{ gridTemplateColumns: `repeat(${layoutConfig.cols}, minmax(0, 1fr))` }}>
            {visibleJobs.map((job) => {
              const source = sourceMap.get(job.video_source_id);
              const meta = LEVEL_META[levels[job.id] ?? "UNKNOWN"];
              const isRunning = job.status === "running";

              return (
                <article key={job.id} className="flex h-full min-h-[455px] flex-col overflow-hidden rounded-[24px] border border-white/10 bg-white/[0.04]">
                  <div className="flex items-center justify-between gap-3 border-b border-white/10 px-4 py-3">
                    <div className="min-w-0">
                      <div className="truncate text-sm font-semibold text-slate-50">#{job.id} {job.name}</div>
                      <div className="truncate text-xs text-slate-400">{source ? `${source.name} · ${source.source_type.toUpperCase()}` : "소스 정보 없음"}</div>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={job.status} />
                      <span className="rounded-full border px-2.5 py-1 text-xs font-semibold" style={{ color: meta.color, background: meta.bg, borderColor: meta.color }}>
                        {meta.label}
                      </span>
                      {isRunning && source?.source_type === "rtsp" ? (
                        <span className="inline-flex items-center gap-1 rounded-full border border-red-400/30 bg-red-500/15 px-2.5 py-1 text-xs font-semibold text-red-100">
                          <span className="h-2 w-2 rounded-full bg-red-400 shadow-[0_0_10px_rgba(248,113,113,0.85)]" />
                          LIVE
                        </span>
                      ) : null}
                    </div>
                  </div>
                  <div className="flex flex-1 flex-col p-4">
                    {isRunning ? (
                      <VideoStream
                        jobId={job.id}
                        actions={
                          <>
                            <button type="button" className="inline-flex h-9 items-center gap-2 rounded-xl border border-rose-400/35 bg-rose-500/12 px-3 text-sm font-medium text-rose-100 transition hover:bg-rose-500/18" onClick={() => handleStop(job.id)}>
                              <Square size={14} /> 중지
                            </button>
                            <button type="button" className="inline-flex h-9 items-center gap-2 rounded-xl border border-white/10 bg-slate-950/60 px-3 text-sm font-medium text-slate-200 transition hover:border-white/20 hover:bg-white/[0.07]" onClick={() => handleDelete(job.id)}>
                              <Trash2 size={14} /> 삭제
                            </button>
                          </>
                        }
                      />
                    ) : (
                      <div className="grid aspect-video flex-1 place-items-center rounded-2xl border border-dashed border-white/10 bg-slate-950/40 px-4 text-center text-sm text-slate-500">
                        실행 중이 아닌 작업입니다. 이 화면에서 바로 시작하거나 삭제할 수 있습니다.
                      </div>
                    )}
                    {!isRunning ? (
                      <div className="mt-4 flex flex-wrap gap-2">
                        <button type="button" className="app-button app-button-primary" onClick={() => handleStart(job.id)}>
                          <PlayCircle size={15} /> 시작
                        </button>
                        <button type="button" className="app-button app-button-ghost" onClick={() => handleDelete(job.id)}>
                          <Trash2 size={15} /> 삭제
                        </button>
                      </div>
                    ) : null}
                  </div>
                </article>
              );
            })}

            {Array.from({ length: Math.max(0, layoutConfig.max - visibleJobs.length) }).map((_, index) => (
              <button
                key={`empty-${index}`}
                type="button"
                onClick={openComposer}
                className="grid h-full min-h-[455px] place-items-center rounded-[24px] border border-dashed border-white/10 bg-slate-950/30 p-5 text-center text-sm text-slate-500 transition hover:border-blue-400/25 hover:bg-blue-500/10 hover:text-slate-200"
              >
                <span className="grid h-14 w-14 place-items-center rounded-full border border-blue-400/25 bg-blue-500/10 text-blue-200">
                  <Plus size={24} />
                </span>
                빈 화면
                <span className="mt-2 text-xs text-slate-600">클릭하면 작업 등록을 시작합니다</span>
              </button>
            ))}
          </div>
        </section>

        {composerOpen ? (
          <div className="fixed inset-0 z-50 flex items-start justify-center p-4 pt-16">
            <button type="button" aria-label="닫기" className="absolute inset-0 bg-slate-950/72 backdrop-blur-sm" onClick={() => setComposerOpen(false)} />
            <div className="relative z-10 w-full max-w-6xl overflow-hidden rounded-[28px] border border-white/10 bg-slate-900 shadow-[0_30px_100px_rgba(2,6,23,0.65)]">
              <div className="flex items-center justify-between border-b border-white/10 px-6 py-4">
                <div>
                  <div className="text-sm font-semibold text-slate-100">새 작업 등록</div>
                  <div className="mt-1 text-xs text-slate-400">파일 업로드, 폴더 영상 선택, RTSP 자동 등록, RTSP 직접 입력을 여기서 시작합니다.</div>
                </div>
                <button type="button" className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-white/10 bg-white/[0.04] text-slate-300 transition hover:border-white/20 hover:bg-white/[0.08]" onClick={() => setComposerOpen(false)}>
                  <X size={18} />
                </button>
              </div>

              <div className="max-h-[78vh] overflow-y-auto p-6">
                {error ? (
                  <div className="mb-5 rounded-2xl border border-rose-400/25 bg-rose-500/10 px-4 py-3 text-sm text-rose-100">
                    {error}
                  </div>
                ) : null}
                {busy === "open-library" ? (
                  <div className="mb-5 flex items-center gap-3 rounded-2xl border border-blue-400/20 bg-blue-500/10 px-4 py-3 text-sm text-blue-200">
                    <LoaderCircle size={15} className="animate-spin" /> 영상 분석 중입니다. 잠시 기다려 주세요…
                  </div>
                ) : null}
                {!(pendingSource && wizard) ? <section className="app-panel border-0 bg-transparent p-0 shadow-none">
                  <div className="mb-5 flex flex-wrap gap-2">
                    {SOURCE_MODE_OPTIONS.map(({ key, label, icon: Icon }) => (
                      <button
                        key={key}
                        type="button"
                        onClick={() => setSourceMode(key)}
                        className={[
                          "inline-flex items-center gap-2 rounded-full border px-4 py-2 text-sm transition duration-150 ease-in-out",
                          sourceMode === key
                            ? "border-blue-400/30 bg-blue-500/15 text-blue-100"
                            : "border-white/10 bg-white/[0.04] text-slate-300 hover:border-blue-400/25 hover:bg-blue-500/10",
                        ].join(" ")}
                      >
                        <Icon size={15} /> {label}
                      </button>
                    ))}
                  </div>

                  {sourceMode === "upload" ? (
                    <div className="grid gap-5">
                      <div className="grid gap-4 xl:grid-cols-[1fr_auto]">
                        <label className="rounded-3xl border border-dashed border-white/15 bg-slate-950/40 p-5">
                          <div className="text-sm font-semibold text-slate-100">업로드할 파일 선택</div>
                          <input type="file" accept="video/*" className="mt-4 block w-full text-sm text-slate-300 file:mr-4 file:rounded-full file:border-0 file:bg-blue-500/15 file:px-4 file:py-2 file:text-sm file:font-semibold file:text-blue-100" onChange={(e) => { const file = e.target.files?.[0] ?? null; setUploadFile(file); if (file && !uploadName) setUploadName(file.name.replace(/\.[^.]+$/, "")); }} />
                        </label>
                        <input className="app-input placeholder:text-slate-500" value={uploadName} onChange={(e) => setUploadName(e.target.value)} placeholder="예: 경부선 상행 / 김천(후방)" />
                        <button type="button" className="app-button app-button-primary h-12 px-5" onClick={handleUploadRegister} disabled={busy === "upload"}>
                          {busy === "upload" ? <LoaderCircle size={16} className="animate-spin" /> : <Upload size={16} />} 업로드 후 분석
                        </button>
                      </div>

                      <div className="rounded-3xl border border-white/10 bg-slate-950/35 p-5">
                        <div className="mb-4 flex items-center justify-between gap-3">
                          <div>
                            <div className="text-sm font-semibold text-slate-100">기본 영상 목록</div>
                            <div className="mt-1 text-xs text-slate-400">지정 폴더 영상은 자동 스캔되어 바로 선택할 수 있습니다.</div>
                          </div>
                          {busy === "scan-uploads" ? <LoaderCircle size={16} className="animate-spin text-slate-400" /> : null}
                        </div>
                        <div className="grid gap-3 md:grid-cols-2">
                          {uploadLibrary.length > 0 ? uploadLibrary.map((item) => (
                            <button key={item.path} type="button" onClick={() => handleOpenUploadSource(item)} disabled={busy === "open-library"} className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-left transition hover:border-blue-400/25 hover:bg-blue-500/10 disabled:opacity-50 disabled:cursor-not-allowed">
                              <div className="truncate text-sm font-medium text-slate-100">{item.source_name || item.filename}</div>
                              <div className="mt-1 text-xs text-slate-400">{item.size_mb.toFixed(1)}MB · {item.registered ? "등록됨" : "미등록"}</div>
                            </button>
                          )) : (
                            <div className="rounded-2xl border border-dashed border-white/10 px-4 py-5 text-sm text-slate-500">
                              폴더에서 감지된 기본 영상이 없습니다.
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  ) : null}

                  {sourceMode === "rtsp_auto" ? (
                    <div className="grid gap-5">
                      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
                        <input className="app-input placeholder:text-slate-500" value={probeName} onChange={(e) => setProbeName(e.target.value)} placeholder="카메라 이름 (예: 자미원-민둥산)" />
                        <input className="app-input placeholder:text-slate-500" value={probeIp} onChange={(e) => setProbeIp(e.target.value)} placeholder="IP 주소 (예: 223.171.73.52)" />
                        <input className="app-input placeholder:text-slate-500" value={probeUser} onChange={(e) => setProbeUser(e.target.value)} placeholder="계정 (예: admin)" />
                        <div className="relative">
                          <input
                            type={showProbePassword ? "text" : "password"}
                            className="app-input pr-12 placeholder:text-slate-500"
                            value={probePassword}
                            onChange={(e) => setProbePassword(e.target.value)}
                            placeholder="비밀번호"
                          />
                          <button type="button" onClick={() => setShowProbePassword((prev) => !prev)} className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 transition hover:text-slate-200" aria-label={showProbePassword ? "비밀번호 숨기기" : "비밀번호 보기"}>
                            {showProbePassword ? <EyeOff size={18} /> : <Eye size={18} />}
                          </button>
                        </div>
                      </div>
                      <button type="button" className="app-button app-button-primary w-fit" onClick={handleProbe} disabled={busy === "probe"}>
                        {busy === "probe" ? <LoaderCircle size={16} className="animate-spin" /> : <Search size={16} />} 자동 탐색
                      </button>

                      {probeResult ? (
                        <div className="rounded-3xl border border-white/10 bg-slate-950/40 p-5">
                          <div className="mb-1 text-xs text-slate-500">{probeResult.manufacturer} · {probeResult.elapsed_sec.toFixed(1)}초 소요</div>
                          {(() => {
                            const urls = probeResult.working_urls.length > 0 ? probeResult.working_urls : (probeResult.candidate_urls ?? []);
                            return urls.length > 0 ? (
                              <div className="space-y-2">
                                {urls.map((url) => (
                                  <label key={url} className={["flex cursor-pointer items-center gap-3 rounded-2xl border px-4 py-3 text-sm transition", selectedProbeUrl === url ? "border-blue-400/40 bg-blue-500/15 text-blue-100" : "border-white/10 bg-white/[0.04] text-slate-300 hover:border-blue-400/25 hover:bg-blue-500/10"].join(" ")}>
                                    <input type="radio" name="probe-url" checked={selectedProbeUrl === url} onChange={() => setSelectedProbeUrl(url)} className="accent-blue-400" />
                                    <span className="break-all font-mono text-xs">{url}</span>
                                    {probeResult.working_urls.includes(url) ? <span className="ml-auto shrink-0 rounded-full border border-emerald-400/30 bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-300">연결 확인</span> : <span className="ml-auto shrink-0 rounded-full border border-amber-400/30 bg-amber-500/10 px-2 py-0.5 text-[10px] font-semibold text-amber-300">후보</span>}
                                  </label>
                                ))}
                                <button type="button" className="app-button app-button-primary mt-2" onClick={handleRegisterProbeResult} disabled={busy === "probe-register" || !selectedProbeUrl}>
                                  {busy === "probe-register" ? <LoaderCircle size={16} className="animate-spin" /> : <CheckCircle2 size={16} />} 선택한 주소로 등록
                                </button>
                              </div>
                            ) : (
                              <div className="rounded-2xl border border-dashed border-white/10 px-4 py-5 text-sm text-slate-500">
                                연결 가능한 RTSP 주소를 찾지 못했습니다. IP·계정 정보를 확인하세요.
                              </div>
                            );
                          })()}
                        </div>
                      ) : null}
                    </div>
                  ) : null}

                  {sourceMode === "rtsp_direct" ? (
                    <div className="grid gap-4 xl:grid-cols-[1fr_1.4fr_auto]">
                      <input className="app-input placeholder:text-slate-500" value={directName} onChange={(e) => setDirectName(e.target.value)} placeholder="예: 동대구역 3번 승강장" />
                      <input className="app-input placeholder:text-slate-500" value={directRtsp} onChange={(e) => setDirectRtsp(e.target.value)} placeholder="예: rtsp://admin:1234@192.168.0.10:554/stream1" />
                      <button type="button" className="app-button app-button-primary h-12 px-5" onClick={handleDirectRegister} disabled={busy === "direct"}>
                        {busy === "direct" ? <LoaderCircle size={16} className="animate-spin" /> : <Wifi size={16} />} 등록 후 분석
                      </button>
                    </div>
                  ) : null}
                </section> : null}
                {pendingSource && wizard ? (
                  <section className="app-panel mt-6 p-6">
                    <div className="flex flex-wrap items-start justify-between gap-4">
                      <div>
                        <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-500">Scene Wizard</p>
                        <h2 className="mt-2 text-2xl font-semibold tracking-[-0.05em] text-slate-50">분석 추천</h2>
                        <p className="mt-2 text-sm leading-7 text-slate-400">
                          현재 영상은 <span className="font-semibold text-slate-100">{wizard.scene_type}</span> 유형으로 판단됩니다.
                          추천 모델을 바로 적용하거나 수정한 뒤 작업을 생성할 수 있습니다.
                        </p>
                      </div>
                      <div className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm text-slate-300">
                        <div className="font-semibold text-slate-100">{pendingSource.name}</div>
                        <div className="mt-1 text-xs text-slate-400">{pendingSource.source_type === "rtsp" ? "RTSP 실시간 소스" : "업로드 영상 소스"}</div>
                      </div>
                    </div>

                    <div className="mt-6 grid gap-4 xl:grid-cols-3">
                      <div className="rounded-3xl border border-white/10 bg-white/[0.04] p-5">
                        <div className="text-xs text-slate-500">장면 유형</div>
                        <div className="mt-3 text-lg font-semibold text-slate-50">{wizard.scene_type}</div>
                      </div>
                      <div className="rounded-3xl border border-white/10 bg-white/[0.04] p-5">
                        <div className="text-xs text-slate-500">감지 태그</div>
                        <div className="mt-3 flex flex-wrap gap-2">
                          {wizard.detected_tags.length > 0 ? wizard.detected_tags.map((tag) => (
                            <span key={tag} className="rounded-full border border-amber-400/30 bg-amber-500/12 px-3 py-1 text-xs font-medium text-amber-100">{tag}</span>
                          )) : <span className="text-sm text-slate-500">감지 태그 없음</span>}
                        </div>
                      </div>
                      <div className="rounded-3xl border border-white/10 bg-white/[0.04] p-5">
                        <div className="text-xs text-slate-500">추천 상태</div>
                        <div className="mt-3 text-sm text-emerald-300">샘플 프레임 {wizard.sample_count}개 기준 추천 완료</div>
                      </div>
                    </div>

                    <div className="mt-6 rounded-3xl border border-white/10 bg-slate-950/40 p-5">
                      <div className="text-sm font-semibold text-slate-100">추천 모델 선택</div>
                      <div className="mt-4 flex flex-wrap gap-2">
                        {MODELS.map(([id, label]) => {
                          const active = selectedModels.includes(id);
                          return (
                            <button
                              key={id}
                              type="button"
                              onClick={() => toggleModel(id)}
                              className={[
                                "rounded-full border px-4 py-2 text-sm transition duration-150 ease-in-out",
                                active
                                  ? "border-blue-400/30 bg-blue-500/15 text-blue-100"
                                  : "border-white/10 bg-white/[0.04] text-slate-300 hover:border-blue-400/25 hover:bg-blue-500/10",
                              ].join(" ")}
                            >
                              {label}
                            </button>
                          );
                        })}
                      </div>
                    </div>

                    <div className="mt-6 flex flex-wrap gap-3">
                      <button type="button" className="app-button app-button-primary" onClick={() => handleCreateJob(true)} disabled={busy === "create" || selectedModels.length === 0}>
                        {busy === "create" ? <LoaderCircle size={16} className="animate-spin" /> : <PlayCircle size={16} />} 추천 적용 후 바로 시작
                      </button>
                      <button type="button" className="app-button app-button-ghost" onClick={() => handleCreateJob(false)} disabled={busy === "create" || selectedModels.length === 0}>
                        등록만 하기
                      </button>
                    </div>
                  </section>
                ) : null}
              </div>
            </div>
          </div>
        ) : null}

        <section className="app-panel p-6">
          <div className="mb-5 flex items-center justify-between gap-3">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-500">Registered Jobs</p>
              <h2 className="mt-2 text-2xl font-semibold tracking-[-0.05em] text-slate-50">등록 작업 목록</h2>
            </div>
            <div className="text-sm text-slate-400">전체 {jobs.length}개 · 실행 {runningJobs.length}개</div>
          </div>

          <div className="grid gap-4 xl:grid-cols-2">
            {jobs.map((job) => {
              const source = sourceMap.get(job.video_source_id);
              const level = LEVEL_META[levels[job.id] ?? "UNKNOWN"];
              const models = parseJsonList(job.selected_models);

              return (
                <article key={job.id} className="app-card p-5">
                  <div className="mb-4 flex flex-wrap items-center gap-2">
                    <h3 className="text-lg font-semibold text-slate-50">#{job.id} {job.name}</h3>
                    <StatusBadge status={job.status} />
                  </div>
                  <p className="text-sm text-slate-400">{source ? `${source.name} · ${source.source_type.toUpperCase()}` : "소스 정보 없음"}</p>
                  <div className="mt-4 flex flex-wrap gap-2">
                    {models.map((model) => (
                      <span key={model} className="rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 text-[11px] text-slate-300">
                        {MODELS.find((item) => item[0] === model)?.[1] ?? model}
                      </span>
                    ))}
                  </div>
                  <div className="mt-4 rounded-2xl border border-white/8 bg-white/[0.04] p-3 text-sm text-slate-300">
                    현재 위험 상태: <span style={{ color: level.color }}>{level.label}</span>
                  </div>
                  <div className="mt-5 flex flex-wrap gap-2">
                    {job.status === "running" ? (
                      <button type="button" className="app-button app-button-danger" onClick={() => handleStop(job.id)}>
                        <Square size={15} /> 중지
                      </button>
                    ) : (
                      <button type="button" className="app-button app-button-primary" onClick={() => handleStart(job.id)}>
                        <PlayCircle size={15} /> 시작
                      </button>
                    )}
                    <button type="button" className="app-button app-button-ghost" onClick={() => handleDelete(job.id)}>
                      <Trash2 size={15} /> 삭제
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
        </section>
      </div>
    </Layout>
  );
}
