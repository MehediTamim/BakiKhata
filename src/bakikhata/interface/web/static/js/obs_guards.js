// Guards card: how often each guard fired, as a bar list. Counts come from the summary, else from the paths.
import { $, el, svg, bn } from "./dom.js";

const FIRED = ["fired", "blocked"];

export function guardCounts(summary, records) {
  const given = summary && summary.guards_fired;
  if (given && typeof given === "object") return Object.entries(given).map(([name, n]) => [name, Number(n) || 0]).filter(([, n]) => n > 0);
  const counts = new Map();
  records.forEach((r) => (Array.isArray(r.path) ? r.path : []).forEach((step) => {
    if (FIRED.includes(step.status)) counts.set(step.name, (counts.get(step.name) || 0) + 1);
  }));
  return [...counts.entries()];
}

function row(name, n, top) {
  const item = el("li", null, "bar-row");
  item.appendChild(el("span", name, "bar-name"));
  const bar = svg("svg", { viewBox: "0 0 100 8", preserveAspectRatio: "none", "aria-hidden": "true" }, "bar-track");
  bar.appendChild(svg("rect", { x: 0, y: 0, width: 100, height: 8, rx: 2 }, "track"));
  bar.appendChild(svg("rect", { x: 0, y: 0, width: Math.max(2, (n / top) * 100), height: 8, rx: 2 }, "fill"));
  item.append(bar, el("span", bn(n), "bar-n"));
  return item;
}

export function renderGuards(summary, records) {
  const entries = guardCounts(summary, records).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  const top = Math.max(1, ...entries.map(([, n]) => n));
  $("guards-list").replaceChildren(...entries.map(([name, n]) => row(name, n, top)));
  $("guards-empty").hidden = entries.length > 0;
  return entries.reduce((sum, [, n]) => sum + n, 0);
}
