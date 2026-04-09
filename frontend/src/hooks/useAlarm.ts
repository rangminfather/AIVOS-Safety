/**
 * Step 30 — 위험 알람 훅
 * CONTACT/CRITICAL clearance 이벤트 감지 시 브라우저 알림 + 비프음
 */
import { useEffect, useRef } from "react";
import { apiGet } from "../api/client";
import type { AnalysisEvent } from "../api/events";

const ALARM_LEVELS = new Set(["CONTACT", "CRITICAL"]);

function parseLevel(event: AnalysisEvent): string {
  if (event.event_level === "critical") return "CONTACT";
  const msg = event.message ?? "";
  if (msg.includes("임박")) return "CRITICAL";
  return "WARNING";
}

function beep(level: "CONTACT" | "CRITICAL") {
  try {
    const ctx = new AudioContext();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.connect(gain);
    gain.connect(ctx.destination);

    osc.frequency.value = level === "CONTACT" ? 880 : 660;
    osc.type = "square";
    gain.gain.setValueAtTime(0.3, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.5);
    osc.start(ctx.currentTime);
    osc.stop(ctx.currentTime + 0.5);

    // CONTACT는 2번 반복
    if (level === "CONTACT") {
      const osc2 = ctx.createOscillator();
      osc2.connect(gain);
      osc2.frequency.value = 880;
      osc2.type = "square";
      gain.gain.setValueAtTime(0.3, ctx.currentTime + 0.6);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 1.1);
      osc2.start(ctx.currentTime + 0.6);
      osc2.stop(ctx.currentTime + 1.1);
    }
  } catch {
    // AudioContext 미지원 시 무시
  }
}

function notify(level: string, message: string) {
  if (Notification.permission !== "granted") return;
  const icon = level === "CONTACT" ? "🔴" : "🟠";
  new Notification(`${icon} AIVOS 위험 감지`, {
    body: message,
    tag: `aivos-${level}`,
  });
}

export function useAlarm(jobId: number, enabled: boolean) {
  const lastIdRef = useRef<number>(0);

  useEffect(() => {
    if (!enabled) return;

    // 브라우저 알림 권한 요청
    if (Notification.permission === "default") {
      Notification.requestPermission();
    }

    async function poll() {
      try {
        const events = await apiGet<AnalysisEvent[]>(
          `/events/?job_id=${jobId}&event_type=clearance&limit=5`
        );
        const newEvents = events.filter((e) => e.id > lastIdRef.current);
        if (newEvents.length === 0) return;

        lastIdRef.current = Math.max(...events.map((e) => e.id));

        for (const e of newEvents.reverse()) {
          const level = parseLevel(e);
          if (!ALARM_LEVELS.has(level)) continue;
          beep(level as "CONTACT" | "CRITICAL");
          notify(level, e.message ?? `이격 경고: ${level}`);
        }
      } catch {
        // 무시
      }
    }

    // 초기 ID 설정 (기존 이벤트로 알람 안 울리게)
    apiGet<AnalysisEvent[]>(`/events/?job_id=${jobId}&event_type=clearance&limit=1`)
      .then((events) => {
        if (events.length > 0) lastIdRef.current = events[0].id;
      })
      .catch(() => {});

    const timer = setInterval(poll, 3_000);
    return () => clearInterval(timer);
  }, [jobId, enabled]);
}
