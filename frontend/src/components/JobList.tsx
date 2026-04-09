import { Eye, Map, Play, Square } from "lucide-react";
import type { AnalysisJob } from "../types/analysisJob";

type JobStatus = "running" | "stopped" | "idle";

interface JobMetric {
  label: string;
  value: string;
}

interface JobCardData {
  job: AnalysisJob;
  sourceLabel: string;
  metrics: JobMetric[];
  healthLabel: string;
}

interface Props {
  jobs: JobCardData[];
  onStart: (jobId: number) => void | Promise<void>;
  onStop: (jobId: number) => void | Promise<void>;
  onPreview: (jobId: number) => void;
  onRoi: (jobId: number) => void;
}

const STATUS_META: Record<JobStatus, { label: string; className: string }> = {
  running: { label: "실행 중", className: "app-badge app-badge-success" },
  stopped: { label: "중지됨", className: "app-badge app-badge-warning" },
  idle: { label: "대기", className: "app-badge app-badge-neutral" },
};

export default function JobList({ jobs, onStart, onStop, onPreview, onRoi }: Props) {
  return (
    <div className="grid gap-4 xl:grid-cols-2">
      {jobs.map(({ job, sourceLabel, metrics, healthLabel }) => {
        const status = (job.status as JobStatus) in STATUS_META ? (job.status as JobStatus) : "idle";
        const meta = STATUS_META[status];

        return (
          <article
            key={job.id}
            className="app-card rounded-[24px] border border-white/10 bg-white/[0.04] p-5 transition duration-150 ease-in-out hover:-translate-y-0.5 hover:border-blue-400/20 hover:shadow-[0_20px_40px_rgba(2,6,23,0.26)]"
          >
            <div className="mb-5 flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
              <div>
                <div className="mb-2 flex flex-wrap items-center gap-2">
                  <h3 className="text-lg font-semibold tracking-[-0.03em] text-slate-50">{job.name}</h3>
                  <span className={meta.className}>{meta.label}</span>
                </div>
                <p className="text-sm text-slate-400">
                  #{job.id} · {sourceLabel}
                </p>
              </div>
              <div className="text-sm font-semibold text-blue-200">{healthLabel}</div>
            </div>

            <div className="mb-5 grid gap-3 sm:grid-cols-3">
              {metrics.map((metric) => (
                <div key={`${job.id}-${metric.label}`} className="rounded-2xl border border-white/8 bg-white/[0.04] p-3">
                  <span className="mb-1 block text-xs text-slate-500">{metric.label}</span>
                  <strong className="text-sm font-semibold text-slate-100">{metric.value}</strong>
                </div>
              ))}
            </div>

            <div className="flex flex-wrap gap-2">
              {status === "running" ? (
                <button type="button" className="app-button app-button-danger" onClick={() => onStop(job.id)}>
                  <Square size={15} />
                  중지
                </button>
              ) : (
                <button type="button" className="app-button app-button-primary" onClick={() => onStart(job.id)}>
                  <Play size={15} />
                  시작
                </button>
              )}
              <button type="button" className="app-button app-button-ghost" onClick={() => onPreview(job.id)}>
                <Eye size={15} />
                미리보기
              </button>
              <button type="button" className="app-button app-button-ghost" onClick={() => onRoi(job.id)}>
                <Map size={15} />
                ROI
              </button>
            </div>
          </article>
        );
      })}
    </div>
  );
}
