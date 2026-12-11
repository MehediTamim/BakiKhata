// The turn list: newest first, filtered by message search, route, tier and outcome; one button per turn.
import { $, el, bn, formatTime } from "./dom.js";
import { tierClass } from "./charts.js";
import { messageOf } from "./turn_text.js";

const KEYS = ["route", "tier", "outcome"];
const filters = { route: "", tier: "", outcome: "" };
let query = "";
// Case-insensitive and composed, so the same Bangla letters typed two ways still match.
const fold = (v) => String(v).normalize("NFC").toLocaleLowerCase();
const text = (v) => (v === undefined || v === null || v === "" ? "-" : String(v));

export const recordId = (r, i) => String(r.id ?? `${r.time}#${i}`);
export const outcomeClass = (o) => (/fail|error|block/i.test(String(o)) ? "bad" : /ask|refus|decline|handoff/i.test(String(o)) ? "warn" : "ok");

function syncOptions(select, values) {
  const key = select.dataset.key;
  const options = [...new Set(values.filter((v) => v !== undefined && v !== null && v !== "").map(String))].sort();
  select.replaceChildren(select.options[0], ...options.map((v) => el("option", v, null, { value: v })));
  if (!options.includes(filters[key])) filters[key] = "";
  select.value = filters[key];
}

export function clearFilters() {
  KEYS.forEach((key) => { filters[key] = ""; });
  query = "";
  $("f-search").value = "";
}

export function initFilters(rerender) {
  $("f-search").addEventListener("input", (e) => { query = fold(e.target.value.trim()); rerender(); });
  KEYS.forEach((key) => $("f-" + key).addEventListener("change", (e) => { filters[key] = e.target.value; rerender(); }));
}

function turnButton(record, id, selected, onPick) {
  const button = el("button", null, "turn" + (id === selected ? " selected" : ""), { type: "button", "aria-pressed": String(id === selected) });
  const message = messageOf(record);
  button.append(
    el("span", message || "-", "c-msg" + (message ? "" : " none"), message ? { title: message } : null),
    el("span", formatTime(record.time), "c-time"), el("span", text(record.route), "c-route"),
    el("span", text(record.tier), "c-tier " + tierClass(record.tier)), el("span", text(record.intent), "c-intent"),
    el("span", bn(Math.round(Number(record.latency_ms) || 0)), "c-ms"),
    el("span", text(record.outcome), "badge " + outcomeClass(record.outcome)),
  );
  button.addEventListener("click", () => onPick(id));
  const item = el("li");
  item.appendChild(button);
  return item;
}

// Returns the filtered records (with their ids) so the caller can keep a valid selection.
export function renderList(records, selected, onPick) {
  KEYS.forEach((key) => syncOptions($("f-" + key), records.map((r) => r[key])));
  const rows = records.map((r, i) => [r, recordId(r, i)]).filter(([r]) => KEYS.every((k) => !filters[k] || String(r[k]) === filters[k]))
    .filter(([r]) => !query || fold(messageOf(r)).includes(query));
  $("turns").replaceChildren(...rows.map(([r, id]) => turnButton(r, id, selected, onPick)));
  $("turns-nomatch").hidden = rows.length > 0 || records.length === 0;
  return rows;
}
