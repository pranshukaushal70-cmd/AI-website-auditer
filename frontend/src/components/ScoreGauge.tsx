import { useEffect, useState } from "react";

export function ScoreGauge({ value, label, compact = false }: { value: number | null | undefined; label: string; compact?: boolean }) {
  const target = value === null || value === undefined || !Number.isFinite(value) ? null : Math.min(100, Math.max(0, value));
  const [display, setDisplay] = useState(target ?? 0);
  useEffect(() => {
    if (target === null) return;
    if (typeof window.matchMedia !== "function" || window.matchMedia("(prefers-reduced-motion: reduce)").matches) { setDisplay(target); return; }
    const started = performance.now();
    let frame = 0;
    const tick = (now: number) => {
      const progress = Math.min(1, (now - started) / 750);
      setDisplay(target * (1 - (1 - progress) ** 3));
      if (progress < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [target]);
  return <div className={`score-gauge ${compact ? "score-gauge-compact" : ""}`} role="img"
    aria-label={`${label}: ${target === null ? "not assessed" : `${target.toFixed(0)} of 100`}`}>
    <svg viewBox="0 0 120 120" aria-hidden="true" focusable="false">
      <circle className="gauge-track" cx="60" cy="60" r="49" pathLength="100" />
      {target !== null && <circle className="gauge-fill" cx="60" cy="60" r="49" pathLength="100" strokeDasharray={`${target} ${100 - target}`} transform="rotate(-90 60 60)" />}
    </svg>
    <span className="gauge-center"><strong>{target === null ? "—" : Math.round(display)}</strong><small>{target === null ? "NO DATA" : "/ 100"}</small></span>
  </div>;
}
