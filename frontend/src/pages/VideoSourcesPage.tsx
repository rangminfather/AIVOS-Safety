import { useEffect, useState } from "react";
import Layout from "../components/Layout";
import { createVideoSource, getVideoSources, setCalibration, clearCalibration } from "../api/videoSources";
import type { VideoSource } from "../types/videoSource";

// ── 캘리브레이션 패널 ─────────────────────────────────────────────────────────
function CalibrationPanel({ source, onUpdate }: { source: VideoSource; onUpdate: () => void }) {
  const [refM, setRefM]   = useState("");
  const [refPx, setRefPx] = useState("");
  const [saving, setSaving] = useState(false);

  const pxPerM = source.px_per_meter;
  const previewPxPerM =
    refM && refPx && Number(refM) > 0 && Number(refPx) > 0
      ? (Number(refPx) / Number(refM)).toFixed(1)
      : null;

  async function handleSave() {
    if (!refM || !refPx) return;
    setSaving(true);
    try {
      await setCalibration(source.id, Number(refPx), Number(refM));
      setRefM("");
      setRefPx("");
      onUpdate();
    } finally {
      setSaving(false);
    }
  }

  async function handleClear() {
    await clearCalibration(source.id);
    onUpdate();
  }

  return (
    <div style={{
      marginTop: 10,
      padding: "10px 14px",
      background: "var(--bg-base)",
      border: "1px solid var(--border)",
      borderRadius: 6,
    }}>
      <div style={{ fontSize: 11, color: "var(--text-muted)", marginBottom: 8, fontWeight: 600, letterSpacing: "0.04em" }}>
        카메라 캘리브레이션
      </div>

      {/* 현재 보정값 */}
      <div style={{ marginBottom: 10 }}>
        {pxPerM ? (
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <span style={{
              padding: "3px 10px", borderRadius: 12,
              background: "#16a34a22", color: "#4ade80",
              fontSize: 12, fontFamily: "var(--font-mono)",
            }}>
              {pxPerM.toFixed(1)} px/m
            </span>
            <span style={{ fontSize: 11, color: "var(--text-muted)" }}>
              1m = {pxPerM.toFixed(0)}px · 30cm = {(pxPerM * 0.3).toFixed(0)}px · 1m = {pxPerM.toFixed(0)}px
            </span>
            <button
              onClick={handleClear}
              style={{ marginLeft: "auto", fontSize: 11, padding: "2px 8px",
                background: "transparent", color: "var(--text-muted)",
                border: "1px solid var(--border)", borderRadius: 4, cursor: "pointer" }}
            >
              초기화
            </button>
          </div>
        ) : (
          <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
            미보정 — Clearance가 픽셀 단위로 표시됩니다
          </span>
        )}
      </div>

      {/* 입력 폼 */}
      <div style={{ display: "flex", gap: 8, alignItems: "flex-end", flexWrap: "wrap" }}>
        <div>
          <div style={{ fontSize: 10, color: "var(--text-muted)", marginBottom: 3 }}>기준 실거리 (m)</div>
          <input
            type="number" min="0.01" step="0.01" value={refM}
            onChange={(e) => setRefM(e.target.value)}
            placeholder="예: 1.435"
            style={{ width: 110, padding: "4px 8px", fontSize: 13 }}
          />
        </div>
        <div>
          <div style={{ fontSize: 10, color: "var(--text-muted)", marginBottom: 3 }}>해당 픽셀 수</div>
          <input
            type="number" min="1" step="1" value={refPx}
            onChange={(e) => setRefPx(e.target.value)}
            placeholder="예: 320"
            style={{ width: 110, padding: "4px 8px", fontSize: 13 }}
          />
        </div>
        {previewPxPerM && (
          <div style={{ fontSize: 12, color: "var(--text-secondary)", paddingBottom: 4 }}>
            → <strong style={{ color: "var(--accent)" }}>{previewPxPerM} px/m</strong>
          </div>
        )}
        <button
          onClick={handleSave}
          disabled={saving || !refM || !refPx}
          style={{
            padding: "5px 14px", fontSize: 12, borderRadius: 4,
            background: "#2563eb", color: "#fff", border: "none",
            cursor: "pointer", opacity: (!refM || !refPx) ? 0.5 : 1,
          }}
        >
          {saving ? "저장 중…" : "보정 저장"}
        </button>
      </div>

      <div style={{ marginTop: 8, fontSize: 10, color: "var(--text-muted)", lineHeight: 1.6 }}>
        💡 <strong>사용 방법</strong>: 화면에서 거리를 알고 있는 물체(예: 궤간 1.435m, 전주 간격 등)를 선택하고
        해당 물체가 화면에서 차지하는 픽셀 수를 측정해 입력하세요.
        보정 후 Clearance가 픽셀이 아닌 실거리(m)로 표시됩니다.
      </div>
    </div>
  );
}

// ── 메인 페이지 ───────────────────────────────────────────────────────────────
export default function VideoSourcesPage() {
  const [sources, setSources] = useState<VideoSource[]>([]);
  const [name, setName] = useState("");
  const [sourceType, setSourceType] = useState("rtsp");
  const [rtspUrl, setRtspUrl] = useState("");
  const [filePath, setFilePath] = useState("");
  const [description, setDescription] = useState("");
  const [expanded, setExpanded] = useState<number | null>(null);

  async function load() {
    const data = await getVideoSources();
    setSources(data);
  }

  useEffect(() => { load(); }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    await createVideoSource({
      name,
      source_type: sourceType,
      rtsp_url: sourceType === "rtsp" ? rtspUrl : null,
      file_path: sourceType === "upload" ? filePath : null,
      description,
    });
    setName(""); setRtspUrl(""); setFilePath(""); setDescription("");
    await load();
  }

  return (
    <Layout title="영상 소스 관리" description="RTSP 카메라 또는 파일을 영상 소스로 등록합니다. 카메라별 캘리브레이션을 설정하면 이격 거리가 실거리(m)로 표시됩니다.">
      {/* 등록 폼 */}
      <div style={{
        background: "var(--bg-surface)", border: "1px solid var(--border)",
        borderRadius: 8, padding: 16, marginBottom: 24,
      }}>
        <div style={{ fontSize: 12, fontWeight: 600, color: "var(--text-muted)", marginBottom: 12, letterSpacing: "0.05em" }}>
          소스 등록
        </div>
        <form onSubmit={handleSubmit} style={{ display: "grid", gap: 8 }}>
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="소스명" required />
          <select value={sourceType} onChange={(e) => setSourceType(e.target.value)}>
            <option value="rtsp">RTSP</option>
            <option value="upload">업로드 파일</option>
          </select>
          {sourceType === "rtsp" ? (
            <input value={rtspUrl} onChange={(e) => setRtspUrl(e.target.value)} placeholder="rtsp://..." required />
          ) : (
            <input value={filePath} onChange={(e) => setFilePath(e.target.value)} placeholder="/path/to/video.mp4" required />
          )}
          <textarea value={description} onChange={(e) => setDescription(e.target.value)} placeholder="설명 (선택)" rows={2} />
          <button type="submit">소스 등록</button>
        </form>
      </div>

      {/* 소스 목록 */}
      <div style={{ fontSize: 12, fontWeight: 600, color: "var(--text-muted)", marginBottom: 10, letterSpacing: "0.05em" }}>
        등록된 소스 ({sources.length})
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        {sources.map((source) => (
          <div key={source.id} style={{
            background: "var(--bg-surface)", border: "1px solid var(--border)",
            borderRadius: 8, padding: "12px 16px",
          }}>
            {/* 소스 헤더 */}
            <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
              <span style={{
                padding: "2px 8px", borderRadius: 10, fontSize: 11,
                background: source.source_type === "rtsp" ? "#1d4ed822" : "#71717a22",
                color: source.source_type === "rtsp" ? "#60a5fa" : "#a1a1aa",
              }}>
                {source.source_type.toUpperCase()}
              </span>
              <span style={{ fontWeight: 600, fontSize: 14 }}>{source.name}</span>
              {source.px_per_meter && (
                <span style={{
                  padding: "2px 8px", borderRadius: 10, fontSize: 11,
                  background: "#16a34a22", color: "#4ade80",
                }}>
                  ✓ {source.px_per_meter.toFixed(1)} px/m
                </span>
              )}
              <button
                onClick={() => setExpanded(expanded === source.id ? null : source.id)}
                style={{
                  marginLeft: "auto", fontSize: 11, padding: "2px 10px",
                  background: "transparent", color: "var(--text-muted)",
                  border: "1px solid var(--border)", borderRadius: 4, cursor: "pointer",
                }}
              >
                {expanded === source.id ? "접기" : "캘리브레이션"}
              </button>
            </div>

            {/* URL/경로 */}
            <div style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 4, fontFamily: "var(--font-mono)" }}>
              {source.rtsp_url || source.file_path || "—"}
            </div>

            {/* 캘리브레이션 패널 (펼쳐진 경우) */}
            {expanded === source.id && (
              <CalibrationPanel source={source} onUpdate={load} />
            )}
          </div>
        ))}
        {sources.length === 0 && (
          <div style={{ color: "var(--text-muted)", fontSize: 13, padding: 16, textAlign: "center" }}>
            등록된 영상 소스가 없습니다
          </div>
        )}
      </div>
    </Layout>
  );
}
