import { type ReactNode, useEffect, useRef, useState } from "react";
import { Pause, Play, WifiOff } from "lucide-react";

const API_BASE = "http://localhost:8000";
const WS_BASE = "ws://localhost:8000";

interface Props {
  jobId: number;
  actions?: ReactNode;
}

interface MediaInfo {
  source_type: "rtsp" | "upload";
  fps: number;
  total_frames: number;
  current_frame: number;
  paused: boolean;
}

interface CellStatsResponse {
  media_info: MediaInfo | null;
}

function fmtTime(sec: number): string {
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${s.toString().padStart(2, "0")}`;
}

export default function VideoStream({ jobId, actions }: Props) {
  const imgRef = useRef<HTMLImageElement>(null);
  const trackRef = useRef<HTMLDivElement>(null);
  const thumbObjectUrlRef = useRef<string | null>(null);
  const thumbRequestIdRef = useRef(0);
  const lastThumbRatioRef = useRef<number | null>(null);
  const dragRatioRef = useRef<number | null>(null);
  const [connected, setConnected] = useState(false);
  const [stats, setStats] = useState<CellStatsResponse | null>(null);
  const [hoveringSlider, setHoveringSlider] = useState(false);
  const [hoverRatio, setHoverRatio] = useState(0);
  const [thumbUrl, setThumbUrl] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [showOverlayControls, setShowOverlayControls] = useState(false);
  const [dragging, setDragging] = useState(false);

  const media = stats?.media_info ?? null;
  const isUpload = media?.source_type === "upload";
  const isPaused = media?.paused ?? false;
  const totalFrames = media?.total_frames ?? 0;
  const currentFrame = media?.current_frame ?? 0;
  const fps = media?.fps && media.fps > 0 ? media.fps : 25;
  const durationSec = totalFrames > 0 ? totalFrames / fps : 0;
  const currentSec = currentFrame / fps;
  const progress = totalFrames > 0 ? Math.min(100, Math.max(0, (currentFrame / totalFrames) * 100)) : 0;
  const activeRatio = dragging && dragRatioRef.current !== null ? dragRatioRef.current : progress / 100;
  const showPaused = Boolean(media && isPaused);

  useEffect(() => {
    const ws = new WebSocket(`${WS_BASE}/ws/stream/${jobId}`);
    ws.binaryType = "blob";
    let prevUrl: string | null = null;

    ws.onopen = () => setConnected(true);
    ws.onclose = () => setConnected(false);
    ws.onerror = () => setConnected(false);
    ws.onmessage = (e) => {
      if (typeof e.data === "string") return;
      const url = URL.createObjectURL(new Blob([e.data], { type: "image/jpeg" }));
      if (imgRef.current) imgRef.current.src = url;
      if (prevUrl) URL.revokeObjectURL(prevUrl);
      prevUrl = url;
    };

    return () => {
      ws.close();
      if (prevUrl) URL.revokeObjectURL(prevUrl);
    };
  }, [jobId]);

  useEffect(() => {
    let cancelled = false;

    async function loadStats() {
      try {
        const res = await fetch(`${API_BASE}/analysis-jobs/${jobId}/cell-stats`);
        if (!res.ok) return;
        const data = (await res.json()) as CellStatsResponse;
        if (!cancelled) setStats(data);
      } catch {
        // ignore
      }
    }

    loadStats();
    const timer = window.setInterval(loadStats, 1000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [jobId]);

  useEffect(() => {
    if (!hoveringSlider || !isUpload) return;
    const roundedRatio = Number(hoverRatio.toFixed(3));
    if (lastThumbRatioRef.current === roundedRatio) return;
    lastThumbRatioRef.current = roundedRatio;

    const requestId = ++thumbRequestIdRef.current;
    const timer = window.setTimeout(async () => {
      try {
        const res = await fetch(
          `${API_BASE}/analysis-jobs/${jobId}/thumbnail?pos=${roundedRatio.toFixed(3)}&_t=${Date.now()}`,
          { cache: "no-store" },
        );
        if (!res.ok || requestId !== thumbRequestIdRef.current) return;
        const blob = await res.blob();
        if (requestId !== thumbRequestIdRef.current) return;
        const nextUrl = URL.createObjectURL(blob);
        if (thumbObjectUrlRef.current) URL.revokeObjectURL(thumbObjectUrlRef.current);
        thumbObjectUrlRef.current = nextUrl;
        setThumbUrl(nextUrl);
      } catch {
        // ignore
      }
    }, 120);

    return () => window.clearTimeout(timer);
  }, [hoveringSlider, hoverRatio, isUpload, jobId]);

  useEffect(() => {
    return () => {
      if (thumbObjectUrlRef.current) {
        URL.revokeObjectURL(thumbObjectUrlRef.current);
        thumbObjectUrlRef.current = null;
      }
    };
  }, []);

  async function handlePauseResume() {
    if (!media || busy) return;
    setBusy(true);
    try {
      const action = isPaused ? "resume" : "pause";
      await fetch(`${API_BASE}/analysis-jobs/${jobId}/${action}`, { method: "POST" });
      setStats((prev) =>
        prev?.media_info ? { ...prev, media_info: { ...prev.media_info, paused: !prev.media_info.paused } } : prev,
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleSeek(ratio: number) {
    if (!isUpload || !media || totalFrames <= 0 || busy) return;
    const targetFrame = Math.max(0, Math.min(totalFrames - 1, Math.round(totalFrames * ratio)));
    setBusy(true);
    try {
      await fetch(`${API_BASE}/analysis-jobs/${jobId}/seek?frame=${targetFrame}`, { method: "POST" });
      setStats((prev) =>
        prev?.media_info ? { ...prev, media_info: { ...prev.media_info, current_frame: targetFrame } } : prev,
      );
    } finally {
      setBusy(false);
    }
  }

  function getRatioFromClientX(clientX: number) {
    const track = trackRef.current;
    if (!track) return 0;
    const rect = track.getBoundingClientRect();
    return Math.max(0, Math.min(1, (clientX - rect.left) / rect.width));
  }

  function updateHover(clientX: number) {
    setHoverRatio(getRatioFromClientX(clientX));
  }

  function beginDrag(clientX: number) {
    const ratio = getRatioFromClientX(clientX);
    dragRatioRef.current = ratio;
    setHoverRatio(ratio);
    setHoveringSlider(true);
    setDragging(true);
  }

  useEffect(() => {
    if (!dragging) return;

    function onMove(event: PointerEvent) {
      const ratio = getRatioFromClientX(event.clientX);
      dragRatioRef.current = ratio;
      setHoverRatio(ratio);
    }

    function onUp() {
      const finalRatio = dragRatioRef.current;
      setDragging(false);
      if (finalRatio !== null) {
        handleSeek(finalRatio).catch(() => undefined);
      }
      dragRatioRef.current = null;
    }

    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp, { once: true });
    return () => {
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
    };
  }, [dragging]);

  return (
    <div className="mt-2 flex h-full flex-col">
      <div
        className="group relative overflow-hidden rounded-2xl border border-white/10 bg-slate-950/50"
        onMouseEnter={() => setShowOverlayControls(true)}
        onMouseLeave={() => {
          setShowOverlayControls(false);
          if (!dragging) setHoveringSlider(false);
          lastThumbRatioRef.current = null;
        }}
      >
        {showPaused ? (
          <div className="absolute left-3 top-3 z-10 inline-flex items-center gap-2 rounded-full border border-amber-400/30 bg-amber-500/15 px-3 py-1.5 text-[11px] font-semibold text-amber-100">
            <Pause size={12} />
            일시정지
          </div>
        ) : null}

        {!connected ? (
          <div className="absolute left-3 top-3 z-10 inline-flex items-center gap-2 rounded-full border border-white/10 bg-slate-900/80 px-3 py-1.5 text-[11px] font-semibold text-slate-300">
            <WifiOff size={12} />
            연결 대기
          </div>
        ) : null}

        <img
          ref={imgRef}
          alt="video stream"
          className="block w-full bg-slate-950"
          style={{ aspectRatio: "16/9", objectFit: "cover" }}
        />

        {isUpload && media ? (
          <div
            className={[
              "absolute inset-x-2 bottom-2 z-10 transition duration-150 ease-in-out",
              showOverlayControls || dragging ? "translate-y-0 opacity-100" : "pointer-events-none translate-y-2 opacity-0",
            ].join(" ")}
          >
            {hoveringSlider && thumbUrl ? (
              <div
                className="pointer-events-none absolute bottom-10 z-10 w-44 overflow-hidden rounded-xl border border-white/10 bg-slate-950 shadow-[0_20px_40px_rgba(2,6,23,0.45)]"
                style={{ left: `calc(${hoverRatio * 100}% - 88px)` }}
              >
                <img src={thumbUrl} alt="thumbnail preview" className="block w-full" />
                <div className="border-t border-white/10 px-3 py-2 text-[11px] text-slate-300">
                  {fmtTime(durationSec * hoverRatio)}
                </div>
              </div>
            ) : null}

            <div className="rounded-xl border border-white/10 bg-slate-950/24 px-2 py-1.5 backdrop-blur-sm">
              <div
                ref={trackRef}
                role="slider"
                aria-label="영상 탐색"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={Math.round(activeRatio * 100)}
                tabIndex={0}
                className="relative h-6 cursor-pointer"
                onPointerDown={(e) => beginDrag(e.clientX)}
                onMouseMove={(e) => {
                  updateHover(e.clientX);
                  setHoveringSlider(true);
                }}
                onMouseEnter={(e) => {
                  updateHover(e.clientX);
                  setHoveringSlider(true);
                }}
                onMouseLeave={() => {
                  if (!dragging) setHoveringSlider(false);
                  lastThumbRatioRef.current = null;
                }}
                onClick={(e) => {
                  const ratio = getRatioFromClientX(e.clientX);
                  handleSeek(ratio).catch(() => undefined);
                }}
              >
                <div className="absolute inset-x-0 top-1/2 h-1.5 -translate-y-1/2 rounded-full bg-slate-800/80" />
                <div
                  className="absolute left-0 top-1/2 h-1.5 -translate-y-1/2 rounded-full bg-blue-500"
                  style={{ width: `${activeRatio * 100}%` }}
                />
                <div
                  className="absolute top-1/2 h-3.5 w-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full border border-white/70 bg-white shadow-[0_0_16px_rgba(59,130,246,0.4)]"
                  style={{ left: `${activeRatio * 100}%` }}
                />
              </div>
              <div className="mt-1 flex items-center justify-between text-[10px] text-slate-200/65">
                <span>00:00</span>
                <span>{fmtTime(dragging && dragRatioRef.current !== null ? durationSec * dragRatioRef.current : currentSec)}</span>
                <span>{fmtTime(durationSec)}</span>
              </div>
            </div>
          </div>
        ) : null}
      </div>

      <div className="mt-3 rounded-2xl border border-white/10 bg-white/[0.04] px-3 py-3">
        <div className="flex min-h-9 flex-wrap items-center gap-2">
          {media ? (
            <button
              type="button"
              onClick={handlePauseResume}
              disabled={busy}
              className="inline-flex h-9 items-center gap-2 rounded-xl border border-white/10 bg-slate-950/60 px-3 text-sm font-medium text-slate-200 transition hover:border-blue-400/25 hover:bg-blue-500/10 disabled:opacity-60"
            >
              {isPaused ? <Play size={14} /> : <Pause size={14} />}
              <span>{isPaused ? "재생" : "일시정지"}</span>
            </button>
          ) : null}

          {actions}

          <div className="inline-flex h-9 items-center rounded-xl border border-white/10 bg-slate-950/60 px-3 text-sm text-slate-300">
            {isUpload ? `${fmtTime(currentSec)} / ${fmtTime(durationSec)}` : "RTSP"}
          </div>
        </div>
      </div>
    </div>
  );
}
