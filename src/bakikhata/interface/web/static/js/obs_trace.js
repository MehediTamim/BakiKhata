// One turn's trace: header facts, a vertical timeline of pipeline steps, a span waterfall, raw fields.
import { $, el, bn, formatTime } from "./dom.js";
import { t, tag } from "./i18n.js";
import { waterfall } from "./charts.js";
import { outcomeClass } from "./obs_list.js";
import { messageOf } from "./turn_text.js";

const STATUSES = ["used", "fired", "passed", "blocked", "skipped"];
const text = (v) => (v === undefined || v === null || v === "" ? "-" : String(v));

function fact(labelKey, value) {
  const box = el("div", null, "fact");
  box.append(tag(el("dt"), labelKey), el("dd", value));
  return box;
}

// The user's message in large type; a muted note with a hint when nothing kept it.
function messageBlock(r) {
  const message = messageOf(r);
  const box = el("div", null, "trace-msg" + (message ? "" : " none"));
  box.appendChild(tag(el("small"), message ? "obs.msg" : "obs.nomsg"));
  if (message) box.appendChild(el("p", message, "msg-text"));
  else box.appendChild(tag(el("p", null, "msg-hint"), "obs.nomsgHint"));
  return box;
}

function header(r) {
  const llm = r.llm || {};
  const box = el("header", null, "trace-head");
  box.appendChild(messageBlock(r));
  const title = el("h2", text(r.intent));
  title.appendChild(el("span", text(r.outcome), "badge " + outcomeClass(r.outcome)));
  const facts = el("dl", null, "facts");
  facts.append(
    fact("th.time", formatTime(r.time)), fact("th.route", text(r.route)), fact("th.tier", text(r.tier)),
    fact("th.source", ["voice", "text"].includes(r.source) ? t("src." + r.source) : text(null)),
    fact("th.ms", bn(Math.round(Number(r.latency_ms) || 0)) + " " + t("unit.ms")),
    fact("stat.calls", bn(llm.count ?? llm.calls ?? 0) + (llm.cached ? ` (${bn(llm.cached)} ${t("cached")})` : "")),
  );
  box.append(title, facts);
  if (r.budget_exceeded) box.appendChild(tag(el("p", null, "callout"), "obs.budget"));
  const failures = Array.isArray(r.failures) ? r.failures : [];
  if (failures.length) box.appendChild(el("p", failures.join(", "), "callout bad"));
  return box;
}

function step(s) {
  const status = STATUSES.includes(s.status) ? s.status : "unknown";
  const item = el("li", null, "step st-" + status);
  const top = el("div", null, "step-top");
  top.append(el("span", text(s.stage), "stage"), el("strong", text(s.name), "step-name"), tag(el("span", null, "badge s-" + status), "st." + status));
  item.appendChild(top);
  if (s.detail) item.appendChild(el("p", typeof s.detail === "object" ? JSON.stringify(s.detail) : String(s.detail), "step-detail"));
  return item;
}

function section(titleKey, ...nodes) {
  const box = el("section", null, "block");
  box.appendChild(tag(el("h3"), titleKey));
  box.append(...nodes);
  return box;
}

function raw(record) {
  const panel = el("details", null, "raw");
  panel.appendChild(tag(el("summary"), "obs.raw"));
  panel.appendChild(el("pre", JSON.stringify(record, null, 2)));
  return panel;
}

export function renderTrace(record) {
  const pane = $("trace");
  if (!record) return pane.replaceChildren(tag(el("p", null, "empty"), "obs.pick"));
  const path = Array.isArray(record.path) ? record.path : [];
  const spans = Array.isArray(record.spans) ? record.spans : [];
  const steps = path.length ? el("ol", null, "steps") : tag(el("p", null, "callout"), "obs.nopath");
  if (path.length) steps.append(...path.map(step));
  const timing = spans.length ? waterfall(spans) : tag(el("p", null, "empty"), "obs.nospans");
  return pane.replaceChildren(header(record), section("obs.steps", steps), section("obs.spans", timing), raw(record));
}
