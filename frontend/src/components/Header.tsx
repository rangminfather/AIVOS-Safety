import { useEffect, useState } from "react";
import { Bell, CircleUserRound, Clock3, ShieldCheck } from "lucide-react";

function formatNow(now: Date) {
  return {
    time: now.toLocaleTimeString("ko-KR", {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hour12: false,
    }),
    date: now.toLocaleDateString("ko-KR", {
      year: "numeric",
      month: "long",
      day: "numeric",
      weekday: "short",
    }),
  };
}

export default function Header() {
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  const { time, date } = formatNow(now);

  return (
    <header className="sticky top-0 z-20 flex flex-col gap-3 border-b border-white/10 bg-slate-950/70 px-5 py-4 backdrop-blur sm:px-8 lg:flex-row lg:items-center lg:justify-between">
      <div className="flex items-center gap-3">
        <div className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.05] px-4 py-2 text-sm text-slate-300">
          <ShieldCheck size={15} />
          <span>시스템 정상 운영 중</span>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <div className="inline-flex items-center gap-3 rounded-full border border-white/10 bg-white/[0.05] px-4 py-2.5">
          <Clock3 size={15} className="text-slate-400" />
          <div>
            <div className="text-sm font-semibold text-slate-100">{time}</div>
            <div className="text-xs text-slate-400">{date}</div>
          </div>
        </div>
        <button
          type="button"
          aria-label="알림"
          className="inline-flex h-11 w-11 items-center justify-center rounded-full border border-white/10 bg-white/[0.05] text-slate-300 transition hover:border-blue-400/30 hover:bg-blue-500/10 hover:text-slate-100"
        >
          <Bell size={17} />
        </button>
        <button
          type="button"
          className="inline-flex h-11 items-center gap-2 rounded-full border border-white/10 bg-white/[0.05] px-4 text-sm font-medium text-slate-200 transition hover:border-blue-400/30 hover:bg-blue-500/10"
        >
          <CircleUserRound size={18} />
          <span>관리자</span>
        </button>
      </div>
    </header>
  );
}
