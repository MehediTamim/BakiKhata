// Inline-SVG charts: a latency bar strip and a stacked tier bar. No libraries.
import { svg, bn } from "./dom.js";
import { t } from "./i18n.js";

export const tierClass = (tier) => {
  const t = String(tier || "").toLowerCase();
  if (t.includes("rule")) return "t-rules";
  if (t.includes("model") || t.includes("llm")) return "t-model";
  return "t-other";
};

// A tier key as the shopkeeper's words (rules, model, neither); unknown keys stay as the server sent them.
export function tierName(tier) {
  const k = String(tier ?? "").toLowerCase();
  if (k.includes("rule")) return t("tier.rules");
  if (k.includes("model") || k.includes("llm")) return t("tier.model");
  if (k === "none" || k === "?" || k === "") return t("tier.none");
  return String(tier);
}

// A waterfall of one turn's spans: a row per span, offset by the time before it.
export function waterfall(spans) {
  const ROW = 28, LABEL = 150, BAR = 330, W = 720;
  const list = spans.map((s) => ({ ...s, ms: Math.max(0, Number(s.ms) || 0) }));
  const total = Math.max(1, list.reduce((sum, s) => sum + s.ms, 0));
  const root = svg("svg", { viewBox: `0 0 ${W} ${Math.max(1, list.length) * ROW}`, role: "img" }, "waterfall");
  let start = 0;
  list.forEach((span, i) => {
    const y = i * ROW;
    const name = svg("text", { x: 0, y: y + 19 }, "wf-name");
    name.textContent = String(span.name ?? "-");
    const x = LABEL + (start / total) * BAR;
    const bar = svg("rect", { x, y: y + 6, width: Math.max(3, (span.ms / total) * BAR), height: 14, rx: 3 },
      "wf-bar" + (span.cached ? " cached" : "") + (span.ok === false ? " bad" : ""));
    const label = svg("text", { x: LABEL + BAR + 12, y: y + 19 }, "wf-ms");
    label.textContent = `${bn(Math.round(span.ms))} ${t("unit.ms")}` + (span.cached ? ` ${t("cached")}` : "");
    root.append(name, bar, label);
    start += span.ms;
  });
  root.setAttribute("aria-label", list.map((s) => `${s.name} ${bn(Math.round(s.ms))}`).join(", "));
  return root;
}

export function tierBar(byTier) {
  const entries = Object.entries(byTier || {}).filter(([, n]) => Number(n) > 0);
  const total = entries.reduce((sum, [, n]) => sum + Number(n), 0);
  const root = svg("svg", { viewBox: "0 0 100 8", preserveAspectRatio: "none", role: "img" }, "tierbar");
  let x = 0;
  entries.forEach(([tier, n]) => {
    const w = (Number(n) / total) * 100;
    root.appendChild(svg("rect", { x, y: 0, width: w, height: 8 }, "seg " + tierClass(tier)));
    x += w;
  });
  root.setAttribute("aria-label", entries.map(([k, n]) => `${tierName(k)} ${bn(n)}`).join(", ") || t("chart.none"));
  return root;
}
