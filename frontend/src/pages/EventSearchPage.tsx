/**
 * Step 35 — 이벤트 검색 페이지
 * 날짜 범위 · 작업 · 이벤트 유형 · 등급 · 키워드 복합 필터 + 페이지네이션
 */
import { useEffect, useRef, useState } from "react";
import Layout from "../components/Layout";
import { apiGet } from "../api/client";
import { getAnalysisJobs } from "../api/analysisJobs";
import type { AnalysisJob } from "../types/analysisJob";
import type { AnalysisEvent } from "../api/events";

const PAGE_SIZE = 50;
const API_BASE = "http://localhost:8000";

// ── 상수 ────────────────────────────────────────────────────
const TYPE_OPTIONS = [
  { value: "", label: "전체 유형" },
  { value: "clearance",  label: "이격 (Clearance)" },
  { value: "detection",  label: "탐지 (Detection)" },
  { value: "intrusion",  label: "침입 (Intrusion)" },
  { value: "job_start",  label: "작업 시작" },
  { value: "job_stop",   label: "작업 중지" },
];

const LEVEL_OPTIONS = [
  { value: "", label: "전체 등급" },
  { value: "critical", label: "위험 (Critical)" },
  { value: "warning",  label: "경고 (Warning)" },
  { value: "info",     label: "정보 (Info)" },
];

const LEVEL_CFG: Record<string, { color: string; label: string; icon: string }> = {
  critical: { color: "#ef4444", label: "위험", icon: "🔴" },
  warning:  { color: "#f59e0b", label: "경고", icon: "🟠" },
  info:     { color: "#38bdf8", label: "정보", icon: "🔵" },
};

function today() {
  return new Date().toISOString().slice(0, 10);
}
function thirtyDaysAgo() {
  const d = new Date();
  d.setDate(d.getDate() - 30);
  return d.toISOString().slice(0, 10);
}

function fmtDateTime(iso: string) {
  return new Date(iso).toLocaleString("ko-KR", {
    year: "2-digit", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", second: "2-digit",
  });
}

// ── 필터 타입 ────────────────────────────────────────────────
interface Filters {
  jobId: string;
  eventType: string;
  eventLevel: string;
  keyword: string;
  dateFrom: string;
  dateTo: string;
}

// ── 컴포넌트 ────────────────────────────────────────────────
export default function EventSearchPage() {
  const [jobs, setJobs] = useState<AnalysisJob[]>([]);
  const [events, setEvents] = useState<AnalysisEvent[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(0);
  const [loading, setLoading] = useState(false);

  const [filters, setFilters] = useState<Filters>({
    jobId:      "",
    eventType:  "",
    eventLevel: "",
    keyword:    "",
    dateFrom:   thirtyDaysAgo(),
    dateTo:     today(),
  });

  // 입력 중 debounce용
  const keywordTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [keywordInput, setKeywordInput] = useState("");

  // ── 작업 목록 로드 ─────────────────────────────────────────
  useEffect(() => {
    getAnalysisJobs().then(setJobs).catch(() => {});
  }, []);

  // ── 이벤트 검색 ──────────────────────────────────────────
  async function search(f: Filters, pageIdx: number) {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (f.jobId)      params.set("job_id",      f.jobId);
      if (f.eventType)  params.set("event_type",  f.eventType);
      if (f.eventLevel) params.set("event_level", f.eventLevel);
      if (f.keyword)    params.set("keyword",     f.keyword);
      if (f.dateFrom)   params.set("date_from",   f.dateFrom);
      if (f.dateTo)     params.set("date_to",     f.dateTo);
      params.set("offset", String(pageIdx * PAGE_SIZE));
      params.set("limit",  String(PAGE_SIZE));

      const [items, cnt] = await Promise.all([
        apiGet<AnalysisEvent[]>(`/events/?${params}`),
        apiGet<{ total: number }>(`/events/count?${params}`),
      ]);
      setEvents(items);
      setTotal(cnt.total);
    } catch {
      setEvents([]);
      setTotal(0);
    } finally {
      setLoading(false);
    }
  }

  // 필터/페이지 변경 시 자동 검색
  useEffect(() => {
    search(filters, page);
  }, [filters, page]);

  // ── 필터 핸들러 ──────────────────────────────────────────
  function setF<K extends keyof Filters>(key: K, value: Filters[K]) {
    setPage(0);
    setFilters((prev) => ({ ...prev, [key]: value }));
  }

  function handleKeywordChange(val: string) {
    setKeywordInput(val);
    if (keywordTimer.current) clearTimeout(keywordTimer.current);
    keywordTimer.current = setTimeout(() => setF("keyword", val), 400);
  }

  function resetFilters() {
    setKeywordInput("");
    setPage(0);
    setFilters({
      jobId: "", eventType: "", eventLevel: "",
      keyword: "", dateFrom: thirtyDaysAgo(), dateTo: today(),
    });
  }

  // ── CSV 다운로드 URL ──────────────────────────────────────
  function buildCsvUrl() {
    const params = new URLSearchParams();
    if (filters.jobId)      params.set("job_id",      filters.jobId);
    if (filters.eventType)  params.set("event_type",  filters.eventType);
    if (filters.eventLevel) params.set("event_level", filters.eventLevel);
    if (filters.keyword)    params.set("keyword",     filters.keyword);
    if (filters.dateFrom)   params.set("date_from",   filters.dateFrom);
    if (filters.dateTo)     params.set("date_to",     filters.dateTo);
    params.set("limit", "10000");
    return `${API_BASE}/events/?${params}`;
  }

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  // ── select 스타일 ─────────────────────────────────────────
  const selectStyle: React.CSSProperties = {
    padding: "6px 10px", borderRadius: 5, fontSize: 12,
    background: "var(--bg-elevated)", color: "var(--text-primary)",
    border: "1px solid var(--border)", cursor: "pointer", minWidth: 140,
  };
  const inputStyle: React.CSSProperties = {
    ...selectStyle, minWidth: 180, outline: "none",
  };

  return (
    <Layout title="이벤트 검색" description="AI가 감지한 위험 이벤트 이력을 조회합니다. 날짜·소스·위험 등급별로 필터링하여 사고 이력을 분석하세요.">

      {/* ── 필터 패널 ─────────────────────────────────────── */}
      <section style={{
        marginBottom: 16, padding: "14px 16px",
        background: "var(--bg-surface)", border: "1px solid var(--border)", borderRadius: 8,
      }}>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 10, alignItems: "flex-end" }}>

          {/* 날짜 범위 */}
          <div>
            <div style={{ fontSize: 11, color: "var(--text-muted)", marginBottom: 4 }}>시작일</div>
            <input
              type="date"
              value={filters.dateFrom}
              max={filters.dateTo || today()}
              onChange={(e) => setF("dateFrom", e.target.value)}
              style={inputStyle}
            />
          </div>
          <div style={{ fontSize: 12, color: "var(--text-muted)", paddingBottom: 6 }}>~</div>
          <div>
            <div style={{ fontSize: 11, color: "var(--text-muted)", marginBottom: 4 }}>종료일</div>
            <input
              type="date"
              value={filters.dateTo}
              min={filters.dateFrom}
              max={today()}
              onChange={(e) => setF("dateTo", e.target.value)}
              style={inputStyle}
            />
          </div>

          {/* 작업 선택 */}
          <div>
            <div style={{ fontSize: 11, color: "var(--text-muted)", marginBottom: 4 }}>작업</div>
            <select value={filters.jobId} onChange={(e) => setF("jobId", e.target.value)} style={selectStyle}>
              <option value="">전체 작업</option>
              {jobs.map((j) => (
                <option key={j.id} value={String(j.id)}>#{j.id} {j.name}</option>
              ))}
            </select>
          </div>

          {/* 이벤트 유형 */}
          <div>
            <div style={{ fontSize: 11, color: "var(--text-muted)", marginBottom: 4 }}>유형</div>
            <select value={filters.eventType} onChange={(e) => setF("eventType", e.target.value)} style={selectStyle}>
              {TYPE_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </select>
          </div>

          {/* 등급 */}
          <div>
            <div style={{ fontSize: 11, color: "var(--text-muted)", marginBottom: 4 }}>등급</div>
            <select value={filters.eventLevel} onChange={(e) => setF("eventLevel", e.target.value)} style={selectStyle}>
              {LEVEL_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </select>
          </div>

          {/* 키워드 */}
          <div style={{ flex: 1, minWidth: 180 }}>
            <div style={{ fontSize: 11, color: "var(--text-muted)", marginBottom: 4 }}>키워드</div>
            <input
              type="text"
              placeholder="메시지 검색..."
              value={keywordInput}
              onChange={(e) => handleKeywordChange(e.target.value)}
              style={{ ...inputStyle, width: "100%", boxSizing: "border-box" }}
            />
          </div>

          {/* 초기화 */}
          <div>
            <button
              onClick={resetFilters}
              style={{
                padding: "7px 14px", fontSize: 12, borderRadius: 5,
                background: "none", color: "var(--text-secondary)",
                border: "1px solid var(--border)", cursor: "pointer",
              }}
            >
              초기화
            </button>
          </div>
        </div>
      </section>

      {/* ── 결과 헤더 ────────────────────────────────────── */}
      <div style={{
        display: "flex", alignItems: "center", gap: 10,
        marginBottom: 8,
      }}>
        <span style={{ fontSize: 13, color: "var(--text-muted)" }}>
          {loading ? "검색 중..." : `총 ${total.toLocaleString()}건`}
        </span>
        <span style={{ flex: 1 }} />
        <span style={{ fontSize: 11, color: "var(--text-muted)" }}>
          {page + 1} / {totalPages} 페이지
        </span>
        <a
          href={buildCsvUrl()}
          download="events.json"
          style={{
            fontSize: 11, padding: "4px 10px", borderRadius: 4,
            background: "var(--bg-elevated)", color: "var(--text-secondary)",
            border: "1px solid var(--border)", textDecoration: "none",
          }}
        >
          📥 JSON 다운로드
        </a>
      </div>

      {/* ── 이벤트 테이블 ─────────────────────────────────── */}
      <div style={{
        background: "var(--bg-surface)", border: "1px solid var(--border)",
        borderRadius: 8, overflow: "hidden",
      }}>
        {/* 헤더 */}
        <div style={{
          display: "grid",
          gridTemplateColumns: "56px 72px 80px 100px 1fr 140px",
          padding: "8px 14px",
          background: "var(--bg-elevated)",
          borderBottom: "1px solid var(--border)",
          fontSize: 11, color: "var(--text-muted)", fontWeight: 600,
          letterSpacing: "0.04em",
        }}>
          <span>ID</span>
          <span>작업</span>
          <span>유형</span>
          <span>등급</span>
          <span>메시지</span>
          <span style={{ textAlign: "right" }}>발생 시각</span>
        </div>

        {/* 바디 */}
        <div style={{ maxHeight: "calc(100vh - 360px)", overflowY: "auto" }}>
          {events.length === 0 ? (
            <div style={{ padding: "24px 14px", textAlign: "center", color: "var(--text-muted)", fontSize: 13 }}>
              {loading ? "..." : "검색 결과가 없습니다"}
            </div>
          ) : (
            events.map((e, i) => {
              const levelCfg = LEVEL_CFG[e.event_level ?? ""] ?? null;
              const isAlt = i % 2 === 1;
              return (
                <div
                  key={e.id}
                  style={{
                    display: "grid",
                    gridTemplateColumns: "56px 72px 80px 100px 1fr 140px",
                    padding: "7px 14px",
                    borderBottom: "1px solid var(--border-muted)",
                    background: isAlt ? "var(--bg-elevated)" : "transparent",
                    fontSize: 12,
                    alignItems: "center",
                  }}
                >
                  {/* ID */}
                  <span style={{ color: "var(--text-muted)", fontFamily: "var(--font-mono)" }}>
                    {e.id}
                  </span>

                  {/* 작업 */}
                  <span style={{ color: "var(--text-secondary)" }}>
                    #{e.job_id}
                  </span>

                  {/* 유형 */}
                  <span style={{
                    color: e.event_type === "clearance" ? "#a78bfa"
                      : e.event_type === "detection" ? "#38bdf8"
                      : e.event_type === "intrusion" ? "#f97316"
                      : "var(--text-secondary)",
                    fontFamily: "var(--font-mono)", fontSize: 11,
                  }}>
                    {e.event_type}
                  </span>

                  {/* 등급 */}
                  <span>
                    {levelCfg ? (
                      <span style={{ color: levelCfg.color, fontSize: 11, fontWeight: 600 }}>
                        {levelCfg.icon} {levelCfg.label}
                      </span>
                    ) : (
                      <span style={{ color: "var(--text-muted)", fontSize: 11 }}>—</span>
                    )}
                  </span>

                  {/* 메시지 */}
                  <span style={{
                    color: "var(--text-primary)",
                    overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap",
                  }}>
                    {e.message ?? <span style={{ color: "var(--text-muted)" }}>—</span>}
                  </span>

                  {/* 시각 */}
                  <span style={{
                    color: "var(--text-muted)", textAlign: "right",
                    fontFamily: "var(--font-mono)", fontSize: 11,
                    whiteSpace: "nowrap",
                  }}>
                    {fmtDateTime(e.created_at)}
                  </span>
                </div>
              );
            })
          )}
        </div>
      </div>

      {/* ── 페이지네이션 ──────────────────────────────────── */}
      <div style={{
        display: "flex", alignItems: "center", justifyContent: "center",
        gap: 6, marginTop: 14,
      }}>
        <PageBtn label="«" disabled={page === 0} onClick={() => setPage(0)} />
        <PageBtn label="‹" disabled={page === 0} onClick={() => setPage(p => p - 1)} />

        {/* 페이지 번호 버튼 */}
        {Array.from({ length: Math.min(7, totalPages) }, (_, i) => {
          // 현재 페이지 중심 7개 윈도우
          let start = Math.max(0, page - 3);
          if (start + 7 > totalPages) start = Math.max(0, totalPages - 7);
          return start + i;
        }).map((p) => (
          <PageBtn key={p} label={String(p + 1)} active={p === page} onClick={() => setPage(p)} />
        ))}

        <PageBtn label="›" disabled={page >= totalPages - 1} onClick={() => setPage(p => p + 1)} />
        <PageBtn label="»" disabled={page >= totalPages - 1} onClick={() => setPage(totalPages - 1)} />
      </div>

    </Layout>
  );
}

function PageBtn({
  label, disabled, active, onClick,
}: {
  label: string; disabled?: boolean; active?: boolean; onClick: () => void;
}) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      style={{
        padding: "5px 10px", minWidth: 32, fontSize: 12, borderRadius: 4,
        border: active ? "1px solid #3b82f6" : "1px solid var(--border)",
        background: active ? "#1e3a5f" : "var(--bg-elevated)",
        color: active ? "#60a5fa" : disabled ? "var(--text-muted)" : "var(--text-secondary)",
        cursor: disabled ? "default" : "pointer",
        opacity: disabled ? 0.4 : 1,
      }}
    >
      {label}
    </button>
  );
}
