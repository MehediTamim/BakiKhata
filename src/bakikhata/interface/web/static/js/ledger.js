// One customer timeline, newest first. Read-only: the ledger is append-only.
import { $, el, bn, taka } from "./dom.js";
import { tag } from "./i18n.js";

const SOURCES = ["voice", "text"];

function amountCell(line) {
  if (line.amount === null || line.amount === undefined) return null;
  const sign = line.kind === "credit" ? "+" : line.kind === "payment" ? "−" : "";
  return el("span", sign + taka(line.amount), "amount " + line.kind);
}

function entryRow(line, reversedIds, lastSaved) {
  const reversed = reversedIds.has(line.id);
  const item = el("li", null, "entry " + line.kind + (reversed ? " reversed" : "") + (line.id === lastSaved ? " last-saved" : ""));
  item.appendChild(el("span", bn(line.at.slice(0, 10)) + " " + bn(line.at.slice(11, 16)), "when"));
  const body = el("div", null, "what");
  body.appendChild(tag(el("strong"), "kind." + line.kind));
  const amount = amountCell(line);
  if (amount) body.appendChild(amount);
  if (line.reverses) body.appendChild(tag(el("small", null, "note"), "note.reverses"));
  if (reversed) body.appendChild(tag(el("small", null, "note"), "note.reversed"));
  if (SOURCES.includes(line.source)) body.appendChild(tag(el("small", null, "note"), "src." + line.source));
  if (line.id === lastSaved) body.appendChild(tag(el("small", null, "note"), "note.last"));
  item.appendChild(body);
  return item;
}

export function renderLedger(customer, lines, lastSavedId) {
  const mine = lines.filter((line) => line.customer === customer.id);
  const reversedIds = new Set(mine.filter((l) => l.reverses).map((l) => l.reverses));
  $("ledger-name").textContent = customer.name;
  const list = $("ledger");
  list.replaceChildren(...mine.map((line) => entryRow(line, reversedIds, lastSavedId)));
  $("ledger-empty").hidden = mine.length > 0;
}
