import { Link, NavLink } from "react-router-dom";
import { useEffect, useState } from "react";
import {
  Activity,
  AlertCircle,
  BookOpenText,
  LayoutDashboard,
  MonitorPlay,
  ServerCog,
} from "lucide-react";

const NAV_ITEMS = [
  { to: "/about", icon: BookOpenText, label: "AIVOS란" },
  { to: "/", icon: LayoutDashboard, label: "대시보드", end: true },
  { to: "/monitoring", icon: MonitorPlay, label: "모니터링" },
  { to: "/events", icon: AlertCircle, label: "이벤트" },
  { to: "/system", icon: ServerCog, label: "시스템 상태" },
];

function useServerStatus() {
  const [ok, setOk] = useState<boolean | null>(null);

  useEffect(() => {
    async function check() {
      try {
        const res = await fetch("http://localhost:8000/metrics/current", {
          signal: AbortSignal.timeout(2000),
        });
        setOk(res.ok);
      } catch {
        setOk(false);
      }
    }

    check();
    const timer = setInterval(check, 10_000);
    return () => clearInterval(timer);
  }, []);

  return ok;
}

export default function Sidebar() {
  const serverOk = useServerStatus();

  return (
    <aside className="border-b border-white/10 bg-slate-950/80 px-5 py-5 backdrop-blur lg:sticky lg:top-0 lg:flex lg:h-screen lg:flex-col lg:gap-8 lg:border-r lg:border-b-0 lg:px-6 lg:py-6">
      <Link
        to="/"
        className="flex items-center gap-4 rounded-2xl outline-none transition duration-150 ease-in-out hover:opacity-90 focus-visible:ring-2 focus-visible:ring-blue-400/40"
      >
        <div className="grid h-12 w-12 place-items-center rounded-2xl border border-blue-400/20 bg-linear-to-br from-blue-500/30 to-blue-500/5 text-blue-300">
          <Activity size={18} strokeWidth={2.2} />
        </div>
        <div>
          <div className="text-xl font-semibold tracking-[-0.04em] text-slate-50">AIVOS</div>
          <div className="text-xs uppercase tracking-[0.14em] text-slate-500">AI Vision Monitoring Platform</div>
        </div>
      </Link>

      <nav className="mt-5 grid gap-2 lg:mt-0">
        {NAV_ITEMS.map(({ to, icon: Icon, label, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              [
                "group flex items-center gap-3 rounded-2xl border px-4 py-3 text-sm font-medium transition duration-150 ease-in-out",
                isActive
                  ? "border-blue-400/30 bg-blue-500/15 text-slate-50 shadow-[inset_0_1px_0_rgba(255,255,255,0.04)]"
                  : "border-transparent text-slate-400 hover:border-white/10 hover:bg-white/[0.05] hover:text-slate-100",
              ].join(" ")
            }
          >
            <Icon size={18} className="shrink-0" />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="mt-5 lg:mt-auto">
        <p className="mb-3 text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-500">서버 상태</p>
        <div className="rounded-3xl border border-white/10 bg-white/[0.05] p-4">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="text-sm font-semibold text-slate-100">AI 분석 서버</p>
              <p className="mt-1 text-sm text-slate-400">localhost:8000</p>
            </div>
            {serverOk === null && <span className="app-badge app-badge-neutral">확인 중</span>}
            {serverOk === true && <span className="app-badge app-badge-success">정상</span>}
            {serverOk === false && <span className="app-badge app-badge-warning">오프라인</span>}
          </div>
        </div>
      </div>
    </aside>
  );
}
