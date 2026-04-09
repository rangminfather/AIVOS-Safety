import { Cpu, Flame, Gauge, HardDrive, TrendingUp } from "lucide-react";

interface MetricCard {
  key: string;
  label: string;
  value: string;
  trend: string;
  status: string;
  tone: "primary" | "success" | "warning" | "danger";
}

const ICONS = {
  cpu: Cpu,
  gpu: Gauge,
  vram: HardDrive,
  temp: Flame,
};

const TONE_STYLES = {
  primary: "text-blue-300 ring-blue-400/20 bg-blue-500/10",
  success: "text-emerald-300 ring-emerald-400/20 bg-emerald-500/10",
  warning: "text-amber-300 ring-amber-400/20 bg-amber-500/10",
  danger: "text-red-300 ring-red-400/20 bg-red-500/10",
};

export default function DashboardCards({ cards }: { cards: MetricCard[] }) {
  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
      {cards.map((card) => {
        const Icon = ICONS[card.key as keyof typeof ICONS] ?? Cpu;
        const toneClasses = TONE_STYLES[card.tone];

        return (
          <article
            key={card.key}
            className="app-card rounded-[24px] border border-white/10 bg-linear-to-b from-slate-900/95 to-slate-900/70 p-5 transition duration-150 ease-in-out hover:-translate-y-0.5 hover:border-blue-400/20 hover:shadow-[0_20px_40px_rgba(2,6,23,0.26)]"
          >
            <div className="mb-6 flex items-center justify-between">
              <span className={`grid h-11 w-11 place-items-center rounded-2xl ring-1 ${toneClasses}`}>
                <Icon size={18} />
              </span>
              <span className="text-xs font-medium uppercase tracking-[0.14em] text-slate-500">
                {card.label}
              </span>
            </div>
            <div className="text-3xl font-semibold tracking-[-0.06em] text-slate-50">{card.value}</div>
            <div className="mt-4 flex items-center justify-between gap-4 text-sm">
              <span className="text-slate-400">{card.status}</span>
              <span className={`inline-flex items-center gap-1.5 ${toneClasses.split(" ")[0]}`}>
                <TrendingUp size={14} />
                {card.trend}
              </span>
            </div>
          </article>
        );
      })}
    </div>
  );
}
