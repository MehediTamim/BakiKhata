// The observability screen: health, summary tiles, guards card, and the turn list with its trace.
import { $, api, el, bn, bus, makePoller } from "./dom.js";
import { tierBar, tierName } from "./charts.js";
import { initFilters, renderList, clearFilters, recordId } from "./obs_list.js";
import { messageOf, jump } from "./turn_text.js";
import { renderTrace } from "./obs_trace.js";
import { renderGuards } from "./obs_guards.js";
import { t, tag } from "./i18n.js";

const KNOWN = ["llm", "speech", "khata"];
const STATUSES = ["ready", "warming", "offline"];
const state = { records: [], summary: {}, selected: null, shown: "" };

function percentile(values, p) {
  if (!values.length) return null;
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.min(sorted.length - 1, Math.ceil((p / 100) * sorted.length) - 1)];
}

// failures arrives as a count or as a {kind: n} map.
const countOf = (v) => (v && typeof v === "object" ? Object.values(v).reduce((n, x) => n + (Number(x) || 0), 0) : Number(v) || 0);

function healthTile(name, component) {
  const status = component ? component.readiness : "unknown";
  const tile = el("li", null, "tile health " + status);
  const title = el("span", KNOWN.includes(name) ? null : name, "label");
  tile.appendChild(KNOWN.includes(name) ? tag(title, "tile." + name) : title);
  tile.appendChild(tag(el("strong"), "status." + (STATUSES.includes(status) ? status : "unknown")));
  if (component && component.hint) tile.setAttribute("title", component.hint);
  return tile;
}

// /api/health lists only the models; the ledger is fine when it can be read.
function khataComponent(result) {
  const ok = result.status === "fulfilled" && result.value.ok;
  return { name: "khata", readiness: ok ? "ready" : "offline", hint: null };
}

function renderHealth(components) {
  const byName = new Map(components.map((c) => [c.name, c]));
  const names = [...KNOWN, ...[...byName.keys()].filter((n) => !KNOWN.includes(n))];
  $("health-tiles").replaceChildren(...names.map((n) => healthTile(n, byName.get(n))));
}

function stat(key, value, extra) {
  const tile = el("li", null, "tile");
  tile.appendChild(tag(el("span", null, "label"), key));
  tile.appendChild(extra ? el("div", null, "share", { id: "tier-chart" }) : el("strong", value));
  if (extra) { tile.lastChild.appendChild(extra); tile.appendChild(el("small", value)); }
  return tile;
}

function tierCounts(records, summary) {
  if (summary.by_tier) return summary.by_tier;
  const counts = {};
  records.forEach((r) => { const k = r.tier || "?"; counts[k] = (counts[k] || 0) + 1; });
  return counts;
}

function renderStats(records, summary, guards) {
  const times = records.map((r) => Number(r.latency_ms)).filter(Number.isFinite);
  const ms = (v) => (v === null || v === undefined ? "-" : bn(Math.round(v)) + " " + t("unit.ms"));
  const llm = (r) => r.llm || {};
  const calls = summary.llm_calls ?? records.reduce((n, r) => n + (llm(r).count || llm(r).calls || 0), 0);
  const hits = summary.cache_hits ?? records.reduce((n, r) => n + (llm(r).cached || 0), 0);
  const tiers = tierCounts(records, summary);
  const share = Object.entries(tiers).map(([k, n]) => `${tierName(k)} ${bn(n)}`).join(", ") || "-";
  $("stat-tiles").replaceChildren(
    stat("stat.turns", bn(summary.count ?? records.length)), stat("stat.p50", ms(summary.p50_ms ?? percentile(times, 50))),
    stat("stat.p95", ms(summary.p95_ms ?? percentile(times, 95))), stat("stat.failures", bn(countOf(summary.failures))),
    stat("stat.calls", bn(calls)), stat("stat.hits", bn(hits)), stat("obs.mix", share, tierBar(tiers)), stat("stat.guards", bn(guards)),
  );
}

function select(id) {
  state.selected = id;
  renderAll();
}

// A "trace" link in chat: show that turn, clearing any filter that would hide it.
function followJump() {
  if (jump.turn === null) return;
  const index = state.records.findIndex((r) => r.turn !== undefined && r.turn !== null && String(r.turn) === jump.turn);
  if (index < 0) return;
  jump.turn = null;
  clearFilters();
  state.selected = recordId(state.records[index], index);
  state.scroll = true;
}

function renderAll() {
  followJump();
  const rows = renderList(state.records, state.selected, select);
  if (!rows.some(([, id]) => id === state.selected)) state.selected = rows.length ? rows[0][1] : null;
  const chosen = rows.find(([, id]) => id === state.selected);
  const key = state.selected + JSON.stringify(chosen ? chosen[0] : null) + (chosen ? messageOf(chosen[0]) : "");
  if (key !== state.shown) { state.shown = key; renderTrace(chosen ? chosen[0] : null); }
  rows.forEach(([, id], i) => { const b = $("turns").children[i].firstChild; const on = id === state.selected; b.classList.toggle("selected", on); b.setAttribute("aria-pressed", String(on)); if (on && state.scroll) b.scrollIntoView({ block: "nearest" }); });
  state.scroll = false;
}

function renderTraces(body) {
  const records = Array.isArray(body.records) ? body.records : [];
  state.summary = body.summary || {};
  state.records = [...records].sort((a, b) => new Date(b.time) - new Date(a.time) || 0);
  $("traces-empty").hidden = records.length > 0;
  renderStats(state.records, state.summary, renderGuards(state.summary, state.records));
  renderAll();
}

async function refresh() {
  const [health, traces, khata] = await Promise.allSettled([api("/api/health"), api("/api/traces?limit=50"), api("/api/customers")]);
  const h = health.status === "fulfilled" && health.value.ok ? health.value.body : {};
  renderHealth([...(Array.isArray(h.components) ? h.components : []), khataComponent(khata)]);
  const body = traces.status === "fulfilled" && traces.value.ok ? traces.value.body : null;
  $("traces-error").hidden = body !== null;
  renderTraces(body || {});
}

initFilters(renderAll);
const poller = makePoller(refresh, 5000);
bus.addEventListener("lang:changed", () => { state.shown = ""; poller.now(); });
export const obsScreen = { activate: () => poller.start(), deactivate: () => poller.stop() };
