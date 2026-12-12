"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { INPUTS, peakAbs, simulate, type InputId } from "@/lib/model";
import type { Fixture } from "@/lib/types";
import s from "./ui.module.css";

const W = 560, H = 180, PAD = 24;

function Plot({ t, series, frame }: { t: number[]; series: { ys: number[]; cls: string; name: string }[]; frame: number }) {
  const max = Math.max(...series.map((x) => peakAbs(x.ys)), 1e-9);
  const tEnd = t[t.length - 1];
  const x = (ti: number) => PAD + (ti / tEnd) * (W - 2 * PAD);
  const y = (v: number) => H / 2 - (v / max) * (H / 2 - PAD / 2);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className={s.plot} role="img" aria-label="Ground-story relative movement over time, model units">
      <line x1={PAD} x2={W - PAD} y1={H / 2} y2={H / 2} className={s.axis} />
      {series.map((sr) => (
        <polyline key={sr.name} className={sr.cls} fill="none" points={sr.ys.map((v, i) => `${x(t[i]).toFixed(1)},${y(v).toFixed(1)}`).join(" ")} />
      ))}
      <line x1={x(t[frame])} x2={x(t[frame])} y1={PAD / 2} y2={H - PAD / 2} className={s.playhead} />
      <text x={PAD} y={H - 4} className={s.tick}>0 s</text>
      <text x={W - PAD} y={H - 4} textAnchor="end" className={s.tick}>{tEnd.toFixed(0)} s</text>
    </svg>
  );
}

function Building({ floors, frame, scale, label }: { floors: number[][]; frame: number; scale: number; label: string }) {
  const fh = 40, bw = 90, base = 170;
  const xs = [0, ...floors.map((f) => f[frame] * scale)];
  return (
    <svg viewBox="-80 0 260 190" className={s.building} role="img" aria-label={label}>
      <line x1={-80} x2={180} y1={base} y2={base} className={s.axis} />
      {floors.map((_, i) => (
        <g key={i}>
          <line x1={xs[i]} y1={base - i * fh} x2={xs[i + 1]} y2={base - (i + 1) * fh} className={s.column} />
          <line x1={xs[i] + bw} y1={base - i * fh} x2={xs[i + 1] + bw} y2={base - (i + 1) * fh} className={s.column} />
          <rect x={xs[i + 1] - 4} y={base - (i + 1) * fh - 5} width={bw + 8} height={8} className={s.slab} />
        </g>
      ))}
      <text x={50} y={186} textAnchor="middle" className={s.tick}>{label}</text>
    </svg>
  );
}

export function Scenario({ scenario }: { scenario: Fixture["scenario"] }) {
  const [inputId, setInputId] = useState<InputId>("short");
  const [compare, setCompare] = useState(false);
  const [frame, setFrame] = useState(0);
  const [playing, setPlaying] = useState(false);
  const raf = useRef(0);

  const base = useMemo(() => simulate({ groundStiffnessFactor: 1, inputId }), [inputId]);
  const alt = useMemo(() => simulate({ groundStiffnessFactor: 2, inputId }), [inputId]);
  const n = base.t.length;
  // Same visual scale for both models so the comparison is fair.
  const scale = 40 / Math.max(peakAbs(base.floors[2]), peakAbs(alt.floors[2]));

  useEffect(() => {
    if (!playing) return;
    const start = performance.now() - (base.t[frame] ?? 0) * 1000;
    const tick = (now: number) => {
      const i = Math.min(n - 1, Math.round(((now - start) / 1000) / (base.t[1] - base.t[0])));
      setFrame(i);
      if (i < n - 1) raf.current = requestAnimationFrame(tick);
      else setPlaying(false);
    };
    raf.current = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- restart only on play/input change
  }, [playing, inputId]);

  const pick = (id: InputId) => { setPlaying(false); setFrame(0); setInputId(id); };
  const series = [{ ys: base.groundDrift, cls: s.lineBase, name: "Baseline model" }];
  if (compare) series.push({ ys: alt.groundDrift, cls: s.lineAlt, name: "Hypothetical: ground story ×2 stiffness" });

  return (
    <section className={s.card} aria-labelledby="scenario-h" data-testid="scenario">
      <h2 id="scenario-h">{scenario.label}</h2>
      <p className={s.warn} data-testid="illustrative-label">
        <strong>Illustrative model output.</strong> Relative movement in this simplified model only. {scenario.validation_note}. Not a prediction, risk score, or safety rating for any building.
      </p>
      <div className={s.controls}>
        <fieldset>
          <legend>Sample input</legend>
          {(Object.keys(INPUTS) as InputId[]).map((id) => (
            <label key={id}><input type="radio" name="input" checked={inputId === id} onChange={() => pick(id)} /> {INPUTS[id].label}</label>
          ))}
        </fieldset>
        <label>
          <input type="checkbox" checked={compare} onChange={(e) => setCompare(e.target.checked)} data-testid="compare-toggle" />{" "}
          Compare a hypothetical model change: ground story ×2 stiffness (a math what-if, not a retrofit)
        </label>
        <div>
          <button onClick={() => { if (frame >= n - 1) setFrame(0); setPlaying(!playing); }} data-testid="play">
            {playing ? "Pause" : frame >= n - 1 ? "Replay" : "Play"}
          </button>{" "}
          <span className={s.small}>t = {base.t[frame].toFixed(2)} s</span>
        </div>
      </div>
      <div className={s.buildings}>
        <Building floors={base.floors} frame={frame} scale={scale} label="Baseline model" />
        {compare && <Building floors={alt.floors} frame={frame} scale={scale} label="Hypothetical ×2" />}
      </div>
      <h3>Ground-story relative movement (model units)</h3>
      <Plot t={base.t} series={series} frame={frame} />
      <ul className={s.legend}>
        {series.map((sr) => (
          <li key={sr.name}><span className={`${s.swatch} ${sr.cls}`} /> {sr.name}: peak {peakAbs(sr.ys).toFixed(3)}</li>
        ))}
      </ul>
      <details>
        <summary>Model assumptions</summary>
        <ul>{scenario.assumptions.map((a) => <li key={a}>{a}</li>)}</ul>
        <p className={s.small}>Input units: {scenario.input_units}. Input type: {scenario.input_type}.{scenario.input_record_source && <> Source: {scenario.input_record_source}</>}</p>
      </details>
    </section>
  );
}
