import { useEffect, useRef } from "react";

type Point = [number, number, number];
const POINTS: Point[] = Array.from({ length: 90 }, (_, i) => {
  const y = 1 - 2 * (i + 0.5) / 90;
  const angle = i * Math.PI * (3 - Math.sqrt(5));
  const radius = Math.sqrt(1 - y * y);
  return [Math.cos(angle) * radius, y, Math.sin(angle) * radius];
});
const EDGES: [number, number][] = POINTS.flatMap((a, i) => POINTS.slice(i + 1).map((b, k) => [i, i + k + 1, Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2])] as const)
  .filter((edge) => edge[2] < 0.47).slice(0, 3).map(([from, to]) => [from, to] as [number, number]));

export function IntelligenceOrb() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const pointer = useRef({ x: 0, y: 0 });

  useEffect(() => {
    const canvas = canvasRef.current;
    const context = canvas?.getContext("2d");
    if (!canvas || !context) return;
    let width = 0, height = 0, frame = 0, last = 0, visible = true;
    const motion = typeof window.matchMedia === "function" ? window.matchMedia("(prefers-reduced-motion: reduce)") : null;
    let reduced = motion?.matches ?? true;
    const draw = (time: number) => {
      if (!width || !height) return;
      context.clearRect(0, 0, width, height);
      const radius = Math.min(width, height) * 0.33;
      const cx = width / 2, cy = height / 2;
      const ay = (reduced ? 0.35 : time * 0.00011) + pointer.current.x * 0.32;
      const ax = -0.2 + pointer.current.y * 0.22;
      const rotate = ([x, y, z]: Point): Point => {
        const xx = x * Math.cos(ay) + z * Math.sin(ay);
        const zz = z * Math.cos(ay) - x * Math.sin(ay);
        return [xx, y * Math.cos(ax) - zz * Math.sin(ax), y * Math.sin(ax) + zz * Math.cos(ax)];
      };
      const projected = POINTS.map(rotate).map(([x, y, z]) => ({ x: cx + x * radius * (1 + z * 0.1), y: cy + y * radius * (1 + z * 0.1), z }));
      const glow = context.createRadialGradient(cx, cy, radius * 0.08, cx, cy, radius * 1.35);
      glow.addColorStop(0, "rgba(100, 65, 240, .16)"); glow.addColorStop(0.7, "rgba(32, 134, 229, .07)"); glow.addColorStop(1, "rgba(32, 134, 229, 0)");
      context.fillStyle = glow; context.beginPath(); context.arc(cx, cy, radius * 1.35, 0, Math.PI * 2); context.fill();
      for (const [a, b] of EDGES) {
        const from = projected[a]!, to = projected[b]!;
        const opacity = 0.08 + Math.max(0, (from.z + to.z) / 2) * 0.28;
        context.strokeStyle = `rgba(89, 188, 250, ${opacity})`;
        context.lineWidth = 0.7;
        context.beginPath(); context.moveTo(from.x, from.y); context.lineTo(to.x, to.y); context.stroke();
      }
      projected.forEach(({ x, y, z }, index) => {
        const front = z > 0.1;
        context.fillStyle = front ? (index % 7 === 0 ? "#b596ff" : "#72d9ff") : "rgba(95, 139, 211, .42)";
        context.beginPath(); context.arc(x, y, front ? (index % 7 === 0 ? 3 : 1.9) : 1.15, 0, Math.PI * 2); context.fill();
      });
      context.strokeStyle = "rgba(124, 137, 255, .22)"; context.lineWidth = 1;
      context.beginPath(); context.ellipse(cx, cy, radius * 1.29, radius * 0.42, -0.28, 0, Math.PI * 2); context.stroke();
      context.beginPath(); context.ellipse(cx, cy, radius * 1.16, radius * 0.75, 0.9, 0, Math.PI * 2); context.stroke();
    };
    const resize = () => {
      const rect = canvas.getBoundingClientRect();
      width = rect.width; height = rect.height;
      const ratio = Math.min(devicePixelRatio || 1, 1.5);
      canvas.width = Math.round(width * ratio); canvas.height = Math.round(height * ratio);
      context.setTransform(ratio, 0, 0, ratio, 0, 0); draw(performance.now());
    };
    const tick = (time: number) => {
      if (visible && !reduced && time - last > 32) { draw(time); last = time; }
      frame = requestAnimationFrame(tick);
    };
    const start = () => { if (!frame && visible && !reduced) frame = requestAnimationFrame(tick); };
    const stop = () => { if (frame) cancelAnimationFrame(frame); frame = 0; };
    const onMotion = () => { reduced = motion?.matches ?? true; if (reduced) stop(); else start(); draw(performance.now()); };
    const observer = typeof IntersectionObserver === "function" ? new IntersectionObserver(([entry]) => {
      visible = Boolean(entry?.isIntersecting); if (visible) start(); else stop();
    }) : null;
    const resizer = typeof ResizeObserver === "function" ? new ResizeObserver(resize) : null;
    motion?.addEventListener("change", onMotion); observer?.observe(canvas); resizer?.observe(canvas);
    resize(); start();
    return () => { stop(); observer?.disconnect(); resizer?.disconnect(); motion?.removeEventListener("change", onMotion); };
  }, []);

  return <div className="orb-visual" onPointerMove={(event) => {
    const rect = event.currentTarget.getBoundingClientRect();
    pointer.current = { x: (event.clientX - rect.left) / rect.width * 2 - 1, y: (event.clientY - rect.top) / rect.height * 2 - 1 };
  }} onPointerLeave={() => { pointer.current = { x: 0, y: 0 }; }}>
    <div className="orb-fallback" aria-hidden="true" /><canvas ref={canvasRef} aria-hidden="true" />
    <div className="orb-cross orb-cross-1" aria-hidden="true">+</div><div className="orb-cross orb-cross-2" aria-hidden="true">+</div>
  </div>;
}
