import { NavLink } from "react-router-dom";
import { useEffect, useState } from "react";
import { apiGet } from "../api/client";
import {
  LayoutDashboard,
  Monitor,
  Search,
  Video,
  Activity,
  AlertTriangle,
} from "lucide-react";

interface ClearanceStats {
  running_jobs: { job_id: number; level: string }[];
}

function useDangerCount() {
  const [count, setCount] = useState(0);
  useEffect(() => {
    async function poll() {
      try {
        const data = await apiGet<ClearanceStats>("/clearance/stats/all");
        const danger = data.running_jobs.filter(
          (j) => j.level === "CONTACT" || j.level === "CRITICAL"
        ).length;
        setCount(danger);
      } catch {}
    }
    poll();
    const t = setInterval(poll, 5_000);
    return () => clearInterval(t);
  }, []);
  return count;
}

const NAV_ITEMS = [
  { to: "/",              icon: LayoutDashboard, label: "대시보드"     },
  { to: "/analysis-jobs",icon: Monitor,          label: "분석 / 모니터링", danger: true },
  { to: "/events",       icon: Search,           label: "이벤트 검색"  },
  { to: "/video-sources",icon: Video,            label: "영상 소스"    },
  { to: "/system",       icon: Activity,         label: "시스템 상태"  },
];

export default function NavMenu({ dangerCount: externalCount }: { dangerCount?: number }) {
  const internalCount = useDangerCount();
  const dangerCount = externalCount ?? internalCount;

  return (
    <nav className="top-nav">
      {NAV_ITEMS.map(({ to, icon: Icon, label, danger }) => (
        <NavLink
          key={to}
          to={to}
          end={to === "/"}
          className={({ isActive }) =>
            "top-nav-item" + (isActive ? " top-nav-item--active" : "")
          }
        >
          <Icon size={15} strokeWidth={1.8} className="top-nav-icon" />
          <span className="top-nav-label">{label}</span>
          {danger && dangerCount > 0 && (
            <span className="top-nav-badge">
              <AlertTriangle size={9} />
              {dangerCount}
            </span>
          )}
        </NavLink>
      ))}
    </nav>
  );
}
