// The customers screen: balances, totals, search, and the selected customer's ledger.
import { $, api, el, taka, bn, bus, makePoller } from "./dom.js";
import { renderLedger } from "./ledger.js";
import { t, tag } from "./i18n.js";

const state = { customers: [], lines: [], notice: null, lastId: null, selected: null, query: "" };

function balanceLabel(owed) {
  if (owed > 0) return { text: t("bal.owes") + " " + taka(owed), cls: "owes" };
  if (owed < 0) return { text: t("bal.advance") + " " + taka(owed), cls: "advance" };
  return { text: t("bal.clear"), cls: "clear" };
}

function customerButton(c) {
  const label = balanceLabel(c.outstanding);
  const button = el("button", null, "customer" + (c.id === state.selected ? " selected" : ""), { type: "button" });
  const name = el("span", null, "who");
  name.appendChild(el("strong", c.name));
  name.appendChild(tag(el("small"), "cat." + c.category));
  if (c.near_limit) name.appendChild(tag(el("small", null, "near"), "khata.near"));
  button.append(name, el("span", label.text, "balance " + label.cls));
  button.addEventListener("click", () => select(c.id));
  return button;
}

function visible() {
  const q = state.query.trim().toLowerCase();
  return state.customers
    .filter((c) => !q || c.name.toLowerCase().includes(q))
    .sort((a, b) => b.outstanding - a.outstanding || a.name.localeCompare(b.name));
}

function renderList() {
  const rows = visible();
  const items = rows.map((c) => {
    const item = el("li");
    item.appendChild(customerButton(c));
    return item;
  });
  $("customer-list").replaceChildren(...items);
  $("customer-none").hidden = rows.length > 0;
}

function renderTotals() {
  const owing = state.customers.filter((c) => c.outstanding > 0);
  $("total-owed").textContent = taka(owing.reduce((sum, c) => sum + c.outstanding, 0));
  $("total-count").textContent = t("khata.people", { n: bn(owing.length) });
  $("khata-notice").hidden = !state.notice;
  $("khata-notice").textContent = state.notice || "";
}

function renderDetail() {
  const customer = state.customers.find((c) => c.id === state.selected);
  $("khata-grid").classList.toggle("open", Boolean(customer));
  $("detail").hidden = !customer;
  if (!customer) return;
  const label = balanceLabel(customer.outstanding);
  $("ledger-balance").textContent = label.text;
  $("ledger-balance").className = "balance " + label.cls;
  $("ledger-limit").textContent = t("khata.limit") + " " + taka(customer.limit);
  renderLedger(customer, state.lines, state.lastId);
}

function render() {
  renderTotals();
  renderList();
  renderDetail();
}

function select(id) {
  state.selected = id;
  render();
  $("detail").focus();
}

async function refresh() {
  const [customers, khata] = await Promise.all([api("/api/customers"), api("/api/khata?limit=500")]);
  if (customers.ok && Array.isArray(customers.body)) state.customers = customers.body;
  if (khata.ok) Object.assign(state, { lines: khata.body.lines || [], notice: khata.body.notice, lastId: khata.body.notice ? khata.body.last_line_id : null });
  render();
}

const poller = makePoller(refresh, 10000);
bus.addEventListener("khata:changed", () => poller.now());
$("customer-search").addEventListener("input", (e) => { state.query = e.target.value; renderList(); });
$("detail-back").addEventListener("click", () => { state.selected = null; render(); });

bus.addEventListener("lang:changed", render);

export const khataScreen = { activate: () => poller.start(), deactivate: () => poller.stop() };
