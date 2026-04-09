import {
  Activity,
  ArrowRight,
  Bot,
  BrainCircuit,
  Cable,
  Camera,
  ChartColumnIncreasing,
  CheckCircle2,
  ClipboardCheck,
  HardHat,
  Radar,
  ScanSearch,
  ShieldAlert,
  Sparkles,
  TrainFront,
  Trees,
  Users,
} from "lucide-react";
import Layout from "../components/Layout";

const capabilityCards = [
  {
    icon: Radar,
    title: "철도 특화 실시간 관제",
    text: "전차선, 선로 주변 식생, 낙석·수목, 인원, 열차 접근 등 철도 운영 시나리오를 한 화면에서 통합 관리합니다.",
  },
  {
    icon: BrainCircuit,
    title: "도메인별 AI 엔진 조합",
    text: "범용 객체탐지 하나에 의존하지 않고 전차선, 식생, 낙석·수목 등 목적별 엔진을 분리해 현장 적용성과 유지보수성을 높입니다.",
  },
  {
    icon: ClipboardCheck,
    title: "운영 판단까지 연결",
    text: "단순 검출 결과를 넘어 ROI, 침범, 이격, 위험구간 규칙을 결합해 관제 담당자가 바로 의사결정할 수 있는 정보로 정리합니다.",
  },
];

const modelRows = [
  ["전차선", "전차선, 브래킷, 절연체, 클램프, 접촉선", "전용 YOLO 세그멘테이션", "전차선 구조물 인식, ROI 생성, 이격 판단의 기준축"],
  ["식생", "저식생, 고식생", "전용 YOLO 세그멘테이션", "전차선·선로 주변 식생 분포와 침범 위험 계산"],
  ["낙석·수목", "암석, 수목, 산사태 계열", "전용 YOLO 탐지", "현장 이벤트성 위험물 탐지, 주야간 모델 분기 가능"],
  ["범용 객체", "사람, 차량, 일반 객체", "범용 YOLO 탐지", "기본 감시와 보조 이벤트 탐지"],
  ["상태 판별", "안전모 착용 여부, 작업자 여부", "2단계 분류 또는 PPE 전용 탐지", "소형 객체·상태 판별 정밀도 보강"],
  ["규칙 엔진", "침범, 이격, 위험도 등급", "후처리 로직", "객체 간 관계를 운영 경보로 변환"],
];

const rolloutRows = [
  ["1단계", "실시간 탐지 안정화", "전차선, 식생, 사람, 열차, 낙석·수목의 탐지·세그멘테이션 성능 확보"],
  ["2단계", "운영 로직 고도화", "ROI, 위험구역, 이격, 접근 경보, 이벤트 기록을 표준화"],
  ["3단계", "정밀 상태 인식", "안전모 착용 여부, 작업자 판별, 오탐 보정용 2단계 분류기 도입"],
  ["4단계", "현장 확장", "노선·카메라별 모델 선택, 프로파일 운영, 리포트 자동화"],
];

const useCases = [
  {
    icon: Cable,
    title: "전차선 이격 감시",
    detail: "전차선 구조물과 식생을 동시 인식하고, 운영 기준에 맞춰 이격 저하를 조기 감지합니다.",
  },
  {
    icon: ShieldAlert,
    title: "위험구역 침범 경보",
    detail: "사람, 차량, 장비가 지정 ROI를 침범하면 즉시 경보와 이벤트 기록으로 연결합니다.",
  },
  {
    icon: HardHat,
    title: "안전보호구 준수 점검",
    detail: "근접 카메라 구간은 안전모 착용 상태를 분류기로 보강해 작업 안전 관리 수준을 끌어올립니다.",
  },
  {
    icon: Trees,
    title: "식생·수목 확장 관리",
    detail: "선로 주변 수목과 관목의 확장 속도를 시각화하고, 유지보수 우선순위를 정하는 데이터로 전환합니다.",
  },
];

function SectionTitle({
  eyebrow,
  title,
  description,
}: {
  eyebrow: string;
  title: string;
  description: string;
}) {
  return (
    <div className="flex flex-col gap-3">
      <p className="text-xs font-semibold uppercase tracking-[0.18em] text-blue-300">{eyebrow}</p>
      <h2 className="text-2xl font-semibold tracking-[-0.05em] text-slate-50 sm:text-3xl">{title}</h2>
      <p className="max-w-4xl text-sm leading-7 text-slate-300 sm:text-[15px]">{description}</p>
    </div>
  );
}

export default function AivosAboutPage() {
  return (
    <Layout
      title="AIVOS란"
      description="AIVOS는 철도 특화 AI 비전 운영 플랫폼입니다. 영상 수집부터 객체 탐지, 상태 판별, 위험 규칙 처리, 이벤트 기록, 운영 대시보드까지 하나의 제품 흐름으로 연결합니다."
    >
      <div className="flex flex-col gap-6">
        <section className="app-panel overflow-hidden rounded-[32px] border border-blue-400/15 bg-[radial-gradient(circle_at_top_left,rgba(59,130,246,0.22),transparent_34%),radial-gradient(circle_at_bottom_right,rgba(16,185,129,0.12),transparent_26%),linear-gradient(135deg,rgba(15,23,42,0.98),rgba(17,24,39,0.94))] p-7 sm:p-8">
          <div className="grid gap-8 lg:grid-cols-[minmax(0,1.3fr)_360px]">
            <div>
              <div className="inline-flex items-center gap-2 rounded-full border border-blue-400/20 bg-blue-500/10 px-4 py-2 text-sm font-medium text-blue-200">
                <Sparkles size={15} />
                <span>철도 안전 운영을 위한 AI Operations Platform</span>
              </div>
              <h2 className="mt-5 max-w-4xl text-4xl font-semibold tracking-[-0.07em] text-slate-50 sm:text-5xl">
                영상 AI를
                <br />
                운영 가능한 철도 안전 시스템으로 바꾸는 플랫폼
              </h2>
              <p className="mt-5 max-w-3xl text-sm leading-8 text-slate-300 sm:text-[15px]">
                AIVOS는 단순 모델 데모가 아니라, 철도 현장의 CCTV와 파일 영상에서 위험 객체를 탐지하고, 현장 규칙에 맞게
                해석해, 관제 담당자가 즉시 설명하고 대응할 수 있는 운영 화면으로 정리하는 제품입니다. 현재 구조는 전차선,
                식생, 낙석·수목, 범용 객체를 모듈형으로 결합하는 방식이며, 향후 안전모와 작업자 상태 판별까지 확장 가능한
                형태로 설계하는 것이 맞습니다.
              </p>

              <div className="mt-7 grid gap-3 sm:grid-cols-3">
                {[
                  ["핵심 방향", "탐지 + 상태판별 + 규칙엔진"],
                  ["적용 분야", "철도 관제, 시설 점검, 유지보수 지원"],
                  ["운영 목표", "조기 감지, 설명 가능성, 현장 확장성"],
                ].map(([label, value]) => (
                  <div key={label} className="rounded-3xl border border-white/10 bg-white/[0.05] p-4">
                    <p className="text-xs font-semibold uppercase tracking-[0.16em] text-slate-500">{label}</p>
                    <p className="mt-3 text-base font-semibold text-slate-50">{value}</p>
                  </div>
                ))}
              </div>
            </div>

            <div className="grid gap-4">
              <div className="rounded-[28px] border border-white/10 bg-slate-950/45 p-5">
                <p className="text-xs font-semibold uppercase tracking-[0.16em] text-slate-500">Executive Summary</p>
                <div className="mt-5 grid gap-3">
                  {[
                    ["관제 대상", "전차선 · 선로 주변 식생 · 낙석 · 수목 · 인원 · 열차"],
                    ["AI 구조", "전용 탐지 모델 + 규칙 엔진 + 선택적 2단계 분류"],
                    ["제품 가치", "현장 경보, 이벤트 기록, 운영 판단 지원"],
                  ].map(([k, v]) => (
                    <div key={k} className="rounded-2xl border border-white/10 bg-white/[0.04] p-4">
                      <div className="text-xs font-semibold uppercase tracking-[0.15em] text-slate-500">{k}</div>
                      <div className="mt-2 text-sm leading-6 text-slate-200">{v}</div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="rounded-[28px] border border-emerald-400/15 bg-emerald-500/[0.08] p-5">
                <div className="flex items-center gap-3">
                  <CheckCircle2 size={18} className="text-emerald-300" />
                  <p className="text-sm font-semibold text-emerald-100">임원 보고용 핵심 메시지</p>
                </div>
                <p className="mt-3 text-sm leading-7 text-emerald-50/90">
                  AIVOS는 개별 AI 모델을 나열하는 시스템이 아니라, 철도 안전 시나리오를 제품으로 묶어 운영 가능한 수준까지
                  끌어올리는 통합 플랫폼입니다.
                </p>
              </div>
            </div>
          </div>
        </section>

        <section className="grid gap-4 lg:grid-cols-3">
          {capabilityCards.map(({ icon: Icon, title, text }) => (
            <article key={title} className="app-card p-6 transition duration-150 ease-in-out hover:-translate-y-0.5 hover:border-blue-400/20 hover:bg-white/[0.06]">
              <div className="inline-flex h-12 w-12 items-center justify-center rounded-2xl border border-blue-400/20 bg-blue-500/10 text-blue-200">
                <Icon size={20} />
              </div>
              <h3 className="mt-5 text-xl font-semibold tracking-[-0.04em] text-slate-50">{title}</h3>
              <p className="mt-3 text-sm leading-7 text-slate-300">{text}</p>
            </article>
          ))}
        </section>

        <section className="app-panel p-7 sm:p-8">
          <SectionTitle
            eyebrow="System Architecture"
            title="AIVOS 시스템 구성도"
            description="AIVOS는 카메라 입력, AI 추론, 규칙 엔진, 운영 UI가 분리된 구조여야 합니다. 이렇게 해야 모델 교체와 현장 확장이 쉬워지고, 설명 가능한 운영 플랫폼으로 유지됩니다."
          />

          <div className="mt-8 grid gap-4 xl:grid-cols-[1fr_80px_1fr_80px_1fr] xl:items-stretch">
            <div className="rounded-[28px] border border-white/10 bg-white/[0.04] p-5">
              <div className="flex items-center gap-3 text-slate-50">
                <Camera size={18} className="text-blue-300" />
                <h3 className="text-lg font-semibold">입력 계층</h3>
              </div>
              <div className="mt-4 grid gap-3">
                {["RTSP 실시간 CCTV", "점검·사고 파일 업로드", "현장별 카메라 프로파일"].map((item) => (
                  <div key={item} className="rounded-2xl border border-white/10 bg-slate-950/40 px-4 py-3 text-sm text-slate-200">
                    {item}
                  </div>
                ))}
              </div>
            </div>

            <div className="hidden items-center justify-center xl:flex">
              <ArrowRight className="text-slate-500" />
            </div>

            <div className="rounded-[28px] border border-blue-400/15 bg-blue-500/[0.08] p-5">
              <div className="flex items-center gap-3 text-slate-50">
                <Bot size={18} className="text-blue-300" />
                <h3 className="text-lg font-semibold">AI 추론 계층</h3>
              </div>
              <div className="mt-4 grid gap-3">
                {[
                  "전차선 전용 세그멘테이션",
                  "식생 전용 세그멘테이션",
                  "낙석·수목 전용 탐지",
                  "범용 객체 탐지",
                  "선택적 상태 분류기",
                ].map((item) => (
                  <div key={item} className="rounded-2xl border border-blue-400/15 bg-slate-950/40 px-4 py-3 text-sm text-slate-100">
                    {item}
                  </div>
                ))}
              </div>
            </div>

            <div className="hidden items-center justify-center xl:flex">
              <ArrowRight className="text-slate-500" />
            </div>

            <div className="rounded-[28px] border border-emerald-400/15 bg-emerald-500/[0.08] p-5">
              <div className="flex items-center gap-3 text-slate-50">
                <ChartColumnIncreasing size={18} className="text-emerald-300" />
                <h3 className="text-lg font-semibold">운영 계층</h3>
              </div>
              <div className="mt-4 grid gap-3">
                {[
                  "ROI · 침범 · 이격 규칙 처리",
                  "이벤트 기록 · 스냅샷 관리",
                  "실시간 비디오월 모니터링",
                  "자원 할당 · 운영 여유도 판단",
                  "관리자 설명용 대시보드",
                ].map((item) => (
                  <div key={item} className="rounded-2xl border border-emerald-400/15 bg-slate-950/40 px-4 py-3 text-sm text-slate-100">
                    {item}
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        <section className="app-panel p-7 sm:p-8">
          <SectionTitle
            eyebrow="Model Strategy"
            title="시스템 사용 모델 및 권장 파이프라인"
            description="철도 관제는 하나의 거대한 모델로 모든 것을 처리하는 것보다, 도메인별 탐지 모델과 상태 분류, 규칙 엔진을 적절히 조합하는 편이 더 강력합니다. 아래 표는 AIVOS에 맞는 현실적인 모델 체계입니다."
          />

          <div className="mt-8 overflow-hidden rounded-[28px] border border-white/10">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-white/10 text-left">
                <thead className="bg-white/[0.05]">
                  <tr className="text-xs font-semibold uppercase tracking-[0.16em] text-slate-400">
                    <th className="px-5 py-4">영역</th>
                    <th className="px-5 py-4">대상</th>
                    <th className="px-5 py-4">권장 모델 방식</th>
                    <th className="px-5 py-4">운영 의미</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/10 bg-slate-950/30">
                  {modelRows.map((row) => (
                    <tr key={row[0]} className="align-top">
                      {row.map((cell, idx) => (
                        <td key={`${row[0]}-${idx}`} className="px-5 py-4 text-sm leading-7 text-slate-200">
                          {cell}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="mt-6 grid gap-4 lg:grid-cols-2">
            <div className="rounded-[28px] border border-amber-400/15 bg-amber-500/[0.08] p-6">
              <div className="flex items-center gap-3">
                <Users size={18} className="text-amber-300" />
                <h3 className="text-lg font-semibold text-slate-50">왜 분류기가 필요한가</h3>
              </div>
              <p className="mt-4 text-sm leading-7 text-slate-200">
                사람, 안전모, 작업자 상태처럼 작은 물체나 미세 상태는 단일 탐지 모델만으로는 한계가 있습니다. 사람 검출 뒤
                머리 또는 상반신 crop을 이용한 2단계 분류를 붙이면 정밀도가 올라가고, 현장 오탐을 줄일 수 있습니다.
              </p>
            </div>

            <div className="rounded-[28px] border border-blue-400/15 bg-blue-500/[0.08] p-6">
              <div className="flex items-center gap-3">
                <ScanSearch size={18} className="text-blue-300" />
                <h3 className="text-lg font-semibold text-slate-50">왜 현재 모델만으로도 시작 가능한가</h3>
              </div>
              <p className="mt-4 text-sm leading-7 text-slate-200">
                전차선, 식생, 낙석·수목, 사람, 열차 같은 핵심 객체는 우선 탐지·세그멘테이션만으로도 제품의 뼈대를 만들 수
                있습니다. 이후 오탐이 큰 항목에만 2단계 분류를 추가하는 전략이 투자 대비 효과가 가장 좋습니다.
              </p>
            </div>
          </div>
        </section>

        <section className="grid gap-6 lg:grid-cols-[1.1fr_0.9fr]">
          <div className="app-panel p-7 sm:p-8">
            <SectionTitle
              eyebrow="Operational Flow"
              title="현장 운영 흐름"
              description="AIVOS는 모델 데모 화면이 아니라, 영상 입력부터 이벤트 판단까지 흐름이 끊기지 않아야 합니다."
            />
            <div className="mt-8 grid gap-4">
              {[
                { icon: Camera, step: "1. 영상 수집", text: "RTSP 실시간 스트림 또는 업로드 영상을 등록하고 작업별 프로파일을 선택합니다." },
                { icon: Activity, step: "2. 실시간 추론", text: "선택된 도메인 모델이 프레임을 처리하고 객체, 마스크, 점수, 상태 후보를 생성합니다." },
                { icon: ShieldAlert, step: "3. 위험 판단", text: "ROI, 침범, 이격, 위험도 규칙을 적용해 단순 검출을 운영 판단 정보로 바꿉니다." },
                { icon: ClipboardCheck, step: "4. 운영 기록", text: "이벤트, 썸네일, 경고 이력, 자원 사용량, 작업 상태를 대시보드에 누적합니다." },
              ].map(({ icon: Icon, step, text }) => (
                <div key={step} className="flex gap-4 rounded-[24px] border border-white/10 bg-white/[0.04] p-5">
                  <div className="mt-1 flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl border border-white/10 bg-slate-950/50 text-blue-200">
                    <Icon size={18} />
                  </div>
                  <div>
                    <h3 className="text-base font-semibold text-slate-50">{step}</h3>
                    <p className="mt-2 text-sm leading-7 text-slate-300">{text}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="app-panel p-7 sm:p-8">
            <SectionTitle
              eyebrow="Roadmap"
              title="도입 및 고도화 단계"
              description="현재 AIVOS는 탐지 중심으로 출발하기 적합하며, 이후 정밀 상태 인식을 선택적으로 확장하는 전략이 맞습니다."
            />
            <div className="mt-8 space-y-4">
              {rolloutRows.map(([phase, title, desc]) => (
                <div key={phase} className="rounded-[24px] border border-white/10 bg-white/[0.04] p-5">
                  <div className="flex items-center justify-between gap-3">
                    <span className="app-badge app-badge-accent">{phase}</span>
                    <span className="text-sm font-semibold text-slate-50">{title}</span>
                  </div>
                  <p className="mt-3 text-sm leading-7 text-slate-300">{desc}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="app-panel p-7 sm:p-8">
          <SectionTitle
            eyebrow="Use Cases"
            title="대표 활용 시나리오"
            description="AIVOS는 기술 스택 소개보다 실제 운영 장면이 잘 보여야 설득력이 높습니다. 아래 시나리오는 현재 시스템과 향후 고도화 방향을 함께 설명하기 좋습니다."
          />

          <div className="mt-8 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            {useCases.map(({ icon: Icon, title, detail }) => (
              <article key={title} className="rounded-[28px] border border-white/10 bg-white/[0.04] p-5 transition duration-150 ease-in-out hover:-translate-y-0.5 hover:border-blue-400/20 hover:bg-white/[0.06]">
                <div className="flex h-12 w-12 items-center justify-center rounded-2xl border border-white/10 bg-slate-950/50 text-blue-200">
                  <Icon size={20} />
                </div>
                <h3 className="mt-5 text-lg font-semibold tracking-[-0.03em] text-slate-50">{title}</h3>
                <p className="mt-3 text-sm leading-7 text-slate-300">{detail}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="app-panel p-7 sm:p-8">
          <SectionTitle
            eyebrow="Executive Message"
            title="한 문장으로 정리하면"
            description="AIVOS는 철도 현장의 다양한 비전 AI 모델을 하나의 운영 플랫폼으로 엮어, 위험을 조기에 감지하고 설명 가능한 관제 체계로 전환하는 시스템입니다."
          />

          <div className="mt-8 grid gap-4 lg:grid-cols-3">
            <div className="rounded-[28px] border border-white/10 bg-white/[0.04] p-6">
              <TrainFront size={20} className="text-blue-300" />
              <h3 className="mt-4 text-lg font-semibold text-slate-50">철도 특화</h3>
              <p className="mt-3 text-sm leading-7 text-slate-300">전차선, 선로, 식생, 낙석, 인원, 열차를 철도 문맥 안에서 해석합니다.</p>
            </div>
            <div className="rounded-[28px] border border-white/10 bg-white/[0.04] p-6">
              <BrainCircuit size={20} className="text-blue-300" />
              <h3 className="mt-4 text-lg font-semibold text-slate-50">모듈형 AI</h3>
              <p className="mt-3 text-sm leading-7 text-slate-300">탐지, 세그멘테이션, 상태 분류, 규칙 엔진을 목적에 맞게 조합합니다.</p>
            </div>
            <div className="rounded-[28px] border border-white/10 bg-white/[0.04] p-6">
              <ShieldAlert size={20} className="text-blue-300" />
              <h3 className="mt-4 text-lg font-semibold text-slate-50">운영 중심</h3>
              <p className="mt-3 text-sm leading-7 text-slate-300">AI 결과를 이벤트, 경보, 자원 관리, 설명 가능한 대시보드로 연결합니다.</p>
            </div>
          </div>
        </section>
      </div>
    </Layout>
  );
}
