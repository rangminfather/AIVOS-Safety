/**
 * ROI polygon 편집기 — 실제 영상 스냅샷 위에서 그리기
 *
 * - 백엔드 GET /snapshot/{jobId} 로 프레임 한 장 로드 → canvas 배경
 * - 클릭으로 꼭짓점 추가, 첫 점(노란색) 근처 클릭 시 polygon 완성
 * - AI 제안 불러오기: GET /roi-proposals/?job_id=X → 캔버스에 표시 → 확정/거부
 * - 저장 시 정규화 좌표 [[x,y],...] (0~1) 반환
 */
import { useEffect, useRef, useState } from "react";
import {
  getProposals,
  patchProposal,
  confirmProposal,
  type RoiProposal,
} from "../api/roiProposals";

const API = "http://localhost:8000";
const CLOSE_RADIUS = 0.03;

interface Point { x: number; y: number }

interface Props {
  jobId: number;
  onSave: (name: string, points: number[][]) => void;
  onCancel: () => void;
}

export default function RoiEditor({ jobId, onSave, onCancel }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const bgRef = useRef<HTMLImageElement | null>(null);
  const [points, setPoints] = useState<Point[]>([]);
  const [closed, setClosed] = useState(false);
  const [roiName, setRoiName] = useState("ROI-1");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // AI 제안 상태
  const [proposals, setProposals] = useState<RoiProposal[]>([]);
  const [loadingProposals, setLoadingProposals] = useState(false);
  const [activeProposal, setActiveProposal] = useState<RoiProposal | null>(null);
  const [proposalMsg, setProposalMsg] = useState("");

  // 스냅샷 로드
  useEffect(() => {
    setLoading(true);
    setError("");
    const img = new Image();
    img.onload = () => {
      bgRef.current = img;
      setLoading(false);
    };
    img.onerror = () => {
      setError("스냅샷을 불러올 수 없습니다. 영상 소스를 확인하세요.");
      setLoading(false);
    };
    img.src = `${API}/snapshot/${jobId}?t=${Date.now()}`;
  }, [jobId]);

  // 그리기 (배경 + polygon)
  useEffect(() => {
    if (loading) return;
    drawAll();
  });

  function drawAll() {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d")!;
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    // 배경 이미지
    if (bgRef.current) {
      ctx.drawImage(bgRef.current, 0, 0, canvas.width, canvas.height);
      ctx.fillStyle = "rgba(0,0,0,0.25)";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
    }

    if (points.length === 0) return;

    const px = (p: Point) => p.x * canvas.width;
    const py = (p: Point) => p.y * canvas.height;

    // 반투명 채우기
    ctx.beginPath();
    ctx.moveTo(px(points[0]), py(points[0]));
    for (let i = 1; i < points.length; i++) ctx.lineTo(px(points[i]), py(points[i]));
    if (closed) ctx.closePath();

    // AI 제안 로드된 경우 주황색, 직접 그린 경우 하늘색
    const isProposal = activeProposal !== null;
    ctx.fillStyle = isProposal ? "rgba(251,146,60,0.2)" : "rgba(0,255,255,0.2)";
    ctx.fill();

    ctx.strokeStyle = isProposal ? "#fb923c" : "#00ffff";
    ctx.lineWidth = 2;
    ctx.stroke();

    // 꼭짓점
    points.forEach((p, i) => {
      ctx.beginPath();
      ctx.arc(px(p), py(p), i === 0 ? 8 : 5, 0, Math.PI * 2);
      ctx.fillStyle = i === 0 ? "#facc15" : (isProposal ? "#fb923c" : "#00ffff");
      ctx.fill();
      ctx.strokeStyle = "#000";
      ctx.lineWidth = 1;
      ctx.stroke();
    });

    // 안내선
    if (!closed && points.length >= 3) {
      const last = points[points.length - 1];
      ctx.beginPath();
      ctx.setLineDash([5, 4]);
      ctx.moveTo(px(last), py(last));
      ctx.lineTo(px(points[0]), py(points[0]));
      ctx.strokeStyle = "rgba(250,204,21,0.6)";
      ctx.lineWidth = 1.5;
      ctx.stroke();
      ctx.setLineDash([]);
    }

    // ROI 이름 표시
    if (closed && points.length > 0) {
      ctx.font = "bold 14px sans-serif";
      ctx.fillStyle = isProposal ? "#fb923c" : "#00ffff";
      ctx.fillText(roiName, px(points[0]) + 6, py(points[0]) - 8);
      if (isProposal) {
        ctx.font = "12px sans-serif";
        ctx.fillStyle = "#fbbf24";
        ctx.fillText(
          `AI 제안 (신뢰도 ${(activeProposal.confidence_score * 100).toFixed(0)}%)`,
          px(points[0]) + 6,
          py(points[0]) + 10,
        );
      }
    }
  }

  function handleClick(e: React.MouseEvent<HTMLCanvasElement>) {
    if (closed) return;
    const canvas = canvasRef.current!;
    const rect = canvas.getBoundingClientRect();
    const nx = (e.clientX - rect.left) / canvas.width;
    const ny = (e.clientY - rect.top) / canvas.height;

    if (points.length >= 3) {
      const dx = nx - points[0].x;
      const dy = ny - points[0].y;
      if (Math.sqrt(dx * dx + dy * dy) < CLOSE_RADIUS) {
        setClosed(true);
        return;
      }
    }
    // 직접 클릭 → AI 제안 해제
    if (activeProposal) setActiveProposal(null);
    setPoints((prev) => [...prev, { x: nx, y: ny }]);
  }

  function handleReset() {
    setPoints([]);
    setClosed(false);
    setActiveProposal(null);
    setProposalMsg("");
  }

  function handleSave() {
    if (points.length < 3) return;
    onSave(roiName, points.map((p) => [p.x, p.y]));
  }

  // AI 제안 불러오기
  async function handleLoadProposals() {
    setLoadingProposals(true);
    setProposalMsg("");
    try {
      const list = await getProposals(jobId);
      const pending = list.filter((p) => p.status === "pending");
      setProposals(pending);
      if (pending.length === 0) {
        setProposalMsg("미확인 AI 제안이 없습니다.");
      } else {
        // 가장 최신(첫 번째) 제안 자동 로드
        loadProposalIntoCanvas(pending[0]);
      }
    } catch {
      setProposalMsg("제안 로드 실패");
    } finally {
      setLoadingProposals(false);
    }
  }

  function loadProposalIntoCanvas(proposal: RoiProposal) {
    const pts = (proposal.confirmed_polygon ?? proposal.polygon_points).map(
      ([x, y]: number[]) => ({ x, y })
    );
    setPoints(pts);
    setClosed(true);
    setActiveProposal(proposal);
    setRoiName(`AI-ROI-${proposal.id}`);
    setProposalMsg(`제안 #${proposal.id} 로드됨 (신뢰도 ${(proposal.confidence_score * 100).toFixed(0)}%, 프레임 ${proposal.frame_count}개)`);
  }

  async function handleConfirmProposal() {
    if (!activeProposal) return;
    try {
      // 사용자가 수정했으면 PATCH로 폴리곤 반영 후 confirm
      const userPts = points.map((p) => [p.x, p.y]);
      await patchProposal(activeProposal.id, { polygon_points: userPts });
      await confirmProposal(activeProposal.id);
      setProposalMsg(`제안 #${activeProposal.id} 확정됨 → ROI 등록 완료`);
      setActiveProposal(null);
      // 다음 pending 제안이 있으면 로드
      const remaining = proposals.filter((p) => p.id !== activeProposal.id);
      setProposals(remaining);
      if (remaining.length > 0) {
        setTimeout(() => loadProposalIntoCanvas(remaining[0]), 800);
      }
    } catch {
      setProposalMsg("확정 실패");
    }
  }

  async function handleRejectProposal() {
    if (!activeProposal) return;
    try {
      await patchProposal(activeProposal.id, { status: "rejected" });
      setProposalMsg(`제안 #${activeProposal.id} 거부됨`);
      setActiveProposal(null);
      handleReset();
      // 다음 pending 제안
      const remaining = proposals.filter((p) => p.id !== activeProposal.id);
      setProposals(remaining);
      if (remaining.length > 0) {
        setTimeout(() => loadProposalIntoCanvas(remaining[0]), 500);
      }
    } catch {
      setProposalMsg("거부 실패");
    }
  }

  return (
    <div style={{ border: "1px solid #334155", borderRadius: 6, padding: 12, marginTop: 10 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 6 }}>
        <span style={{ fontWeight: 600, color: "#00ffff" }}>ROI 영역 설정</span>
        <button
          onClick={handleLoadProposals}
          disabled={loadingProposals}
          style={{
            fontSize: 12, padding: "3px 10px",
            background: "#92400e", color: "#fbbf24",
            border: "1px solid #fb923c", borderRadius: 4, cursor: "pointer",
          }}
        >
          {loadingProposals ? "로딩..." : "AI 제안 불러오기"}
        </button>
        {proposals.length > 0 && (
          <span style={{
            fontSize: 11, background: "#dc2626", color: "#fff",
            borderRadius: 10, padding: "1px 7px",
          }}>
            {proposals.length}개 대기
          </span>
        )}
      </div>

      {proposalMsg && (
        <div style={{ fontSize: 12, color: "#fbbf24", marginBottom: 6, padding: "4px 8px", background: "#1c1917", borderRadius: 4 }}>
          {proposalMsg}
        </div>
      )}

      {loading && (
        <div style={{ padding: 20, color: "var(--text-secondary)", textAlign: "center" }}>스냅샷 로딩 중...</div>
      )}
      {error && (
        <div style={{ padding: 10, color: "#ef4444", fontSize: 13 }}>{error}</div>
      )}

      {!loading && !error && (
        <>
          <div style={{ fontSize: 12, color: "var(--text-secondary)", marginBottom: 6 }}>
            {activeProposal
              ? "AI 제안 폴리곤이 로드되었습니다. 수정하거나 그대로 확정하세요."
              : <>클릭으로 꼭짓점 추가 → <span style={{ color: "#facc15" }}>첫 점(노란색)</span> 근처 클릭 시 완성</>
            }
          </div>
          <canvas
            ref={canvasRef}
            width={960}
            height={540}
            onClick={handleClick}
            style={{
              display: "block",
              width: "100%",
              border: `1px solid ${activeProposal ? "#fb923c" : "var(--border)"}`,
              cursor: closed ? "default" : "crosshair",
              borderRadius: 4,
            }}
          />
        </>
      )}

      <div style={{ display: "flex", gap: 8, marginTop: 10, alignItems: "center", flexWrap: "wrap" }}>
        <input
          value={roiName}
          onChange={(e) => setRoiName(e.target.value)}
          placeholder="ROI 이름"
          style={{ flex: 1, minWidth: 120 }}
        />
        <span style={{ fontSize: 12, color: "var(--text-secondary)" }}>
          꼭짓점 {points.length}개 {closed ? "완성" : points.length >= 3 ? "— 첫 점 클릭해서 완성" : ""}
        </span>
        <button onClick={handleReset} style={{ fontSize: 12 }}>초기화</button>

        {/* AI 제안이 로드된 경우: 확정/거부 버튼 */}
        {activeProposal ? (
          <>
            <button
              onClick={handleConfirmProposal}
              style={{
                background: "#16a34a", color: "#fff", border: "none",
                borderRadius: 4, padding: "4px 14px", cursor: "pointer",
              }}
            >
              확정 (ROI 등록)
            </button>
            <button
              onClick={handleRejectProposal}
              style={{
                background: "#dc2626", color: "#fff", border: "none",
                borderRadius: 4, padding: "4px 14px", cursor: "pointer",
              }}
            >
              거부
            </button>
          </>
        ) : (
          <button
            onClick={handleSave}
            disabled={points.length < 3}
            style={{
              background: points.length >= 3 ? "#16a34a" : "var(--bg-elevated)",
              color: "#fff", border: "none", borderRadius: 4, padding: "4px 14px", cursor: "pointer",
            }}
          >
            저장
          </button>
        )}
        <button onClick={onCancel} style={{ fontSize: 12 }}>취소</button>
      </div>
    </div>
  );
}
