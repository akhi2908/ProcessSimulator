import { useEffect, useRef } from "react";
import uPlot from "uplot";
import "uplot/dist/uPlot.min.css";
import type { Point } from "../api";
import { tickLabel } from "../time";

export interface ChartLine {
  label: string;
  color: string;
  points: Point[];
  dashed?: boolean;
  stepped?: boolean; // setpoints change in steps
}

interface Props {
  lines: ChartLine[];
  xRange: [number, number]; // ms
  yRange: [number, number] | null; // null: fit the data
  yLabel: string;
  markers: number[]; // ms: operator entries, drawn as dashed vertical lines
}

const AXIS = { stroke: "#8B949E", grid: { stroke: "#232A33", width: 1 }, ticks: { stroke: "#232A33", width: 1 } };
const HEIGHT = 190;

/** Align each line's points on one time axis (seconds), with null where a line has no point. */
function toData(lines: ChartLine[]): uPlot.AlignedData {
  const tables = lines.map(
    (l) => [l.points.map((p) => p[0] / 1000), l.points.map((p) => p[1])] as [number[], (number | null)[]],
  );
  if (tables.length === 0) return [[]];
  return tables.length === 1 ? (tables[0] as uPlot.AlignedData) : uPlot.join(tables);
}

function markerPlugin(markers: { current: number[] }): uPlot.Plugin {
  return {
    hooks: {
      draw: (u: uPlot) => {
        const { ctx, bbox } = u;
        ctx.save();
        ctx.strokeStyle = "#F5A524";
        ctx.lineWidth = 1;
        ctx.setLineDash([4, 4]);
        for (const ms of markers.current) {
          const x = Math.round(u.valToPos(ms / 1000, "x", true));
          if (x < bbox.left || x > bbox.left + bbox.width) continue;
          ctx.beginPath();
          ctx.moveTo(x, bbox.top);
          ctx.lineTo(x, bbox.top + bbox.height);
          ctx.stroke();
        }
        ctx.restore();
      },
    },
  };
}

export function TrendChart({ lines, xRange, yRange, yLabel, markers }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const plot = useRef<uPlot | null>(null);
  const ranges = useRef({ x: xRange, y: yRange });
  const markerRef = useRef(markers);
  ranges.current = { x: xRange, y: yRange };
  markerRef.current = markers;
  const shape = lines.map((l) => `${l.label}|${l.color}|${l.dashed ? 1 : 0}|${l.stepped ? 1 : 0}`).join(",") + `|${yLabel}`;

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const opts: uPlot.Options = {
      width: el.clientWidth,
      height: HEIGHT,
      legend: { show: false },
      cursor: { drag: { x: false, y: false } },
      tzDate: (ts) => uPlot.tzDate(new Date(ts * 1000), "Etc/UTC"),
      scales: {
        x: { time: true, range: () => [ranges.current.x[0] / 1000, ranges.current.x[1] / 1000] },
        y: {
          range: (_u, min, max) => {
            const fixed = ranges.current.y;
            if (fixed) return fixed;
            if (min === null || max === null) return [0, 1];
            const pad = (max - min) * 0.08 || Math.abs(max) * 0.01 || 1;
            return [min - pad, max + pad];
          },
        },
      },
      axes: [
        {
          ...AXIS,
          space: 80,
          values: (u, splits) => {
            const span = ((u.scales.x.max ?? 0) - (u.scales.x.min ?? 0)) * 1000;
            return splits.map((v) => tickLabel(v * 1000, span));
          },
        },
        { ...AXIS, label: yLabel, labelSize: 18, size: 56, labelFont: "12px Inter", font: "11px JetBrains Mono" },
      ],
      series: [
        {},
        ...lines.map((l) => ({
          label: l.label,
          stroke: l.color,
          width: 1.75,
          dash: l.dashed ? [6, 4] : undefined,
          spanGaps: false,
          points: { show: false },
          paths: l.stepped ? uPlot.paths.stepped?.({ align: 1 }) : undefined,
        })),
      ],
      plugins: [markerPlugin(markerRef)],
    };
    const u = new uPlot(opts, toData(lines), el);
    plot.current = u;
    const ro = new ResizeObserver(() => u.setSize({ width: el.clientWidth, height: HEIGHT }));
    ro.observe(el);
    return () => {
      ro.disconnect();
      u.destroy();
      plot.current = null;
    };
    // Rebuilt only when the set of lines changes; data and ranges update below.
  }, [shape]);

  useEffect(() => {
    plot.current?.setData(toData(lines));
  }, [lines, xRange, yRange, markers]);

  return <div ref={box} className="chart" />;
}
