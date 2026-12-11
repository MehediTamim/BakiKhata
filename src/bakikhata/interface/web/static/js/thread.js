// The conversation view: bubbles, read-back cards, tap buttons, the "why" panel, typing dots.
import { $, el, bn } from "./dom.js";
import { t, tag } from "./i18n.js";
import { jump } from "./turn_text.js";

const LABELLED = ["ask", "refuse", "decline", "do"];
const YES = "হ্যাঁ";
const state = { choices: null };

function scrollDown() {
  const log = $("conversation");
  log.scrollTop = log.scrollHeight;
}

export function addMessage(role, text, kind) {
  $("empty").hidden = true;
  const row = el("div", null, "msg " + role);
  const bubble = el("div", null, "bubble " + (kind || ""));
  if (LABELLED.includes(kind)) bubble.appendChild(tag(el("span", null, "tag"), "tag." + kind));
  bubble.appendChild(el("p", text));
  row.appendChild(bubble);
  $("conversation").insertBefore(row, $("typing"));
  scrollDown();
  return row;
}

export function setTyping(on) {
  $("typing").hidden = !on;
  $("conversation").setAttribute("aria-busy", String(on));
  if (on) scrollDown();
}

export function clearChoices() {
  if (state.choices) state.choices.remove();
  state.choices = null;
}

export function lockChoices() {
  if (state.choices) state.choices.querySelectorAll("button").forEach((b) => { b.disabled = true; });
}

function choiceButton(choice, index, yesNo, onPick) {
  let cls = "chip";
  if (yesNo) cls = choice === YES ? "btn yes" : "btn no";
  else if (index === 0) cls = "chip first";
  const button = el("button", choice, cls, { type: "button" });
  button.addEventListener("click", () => onPick(choice));
  return button;
}

export function showChoices(row, choices, onPick) {
  clearChoices();
  if (!choices.length) return;
  const yesNo = choices.length === 2 && choices[0] === YES;
  const group = el("div", null, "choices" + (yesNo ? " readback" : ""), { role: "group", "aria-label": t("chat.choose"), "data-i18n-aria-label": "chat.choose" });
  choices.forEach((c, i) => group.appendChild(choiceButton(c, i, yesNo, onPick)));
  row.appendChild(group);
  state.choices = group;
  group.querySelector("button").focus();
  scrollDown();
}

function whyPanel(why) {
  const rows = [
    ["why.tier", why.tier], ["why.guards", (why.guards || []).join(", ")],
    ["why.source", why.customer_source],
    ["why.failure", why.model_failure], ["why.ms", bn(why.elapsed_ms ?? 0)],
  ];
  const panel = el("details", null, "why");
  panel.appendChild(tag(el("summary"), "chat.why"));
  const list = el("dl");
  rows.forEach(([name, value]) => {
    list.appendChild(tag(el("dt"), name));
    list.appendChild(el("dd", value || "-"));
  });
  panel.appendChild(list);
  return panel;
}

function traceLink(turn) {
  const link = tag(el("a", null, "trace-link", { href: "#obs" }), "chat.trace");
  link.addEventListener("click", () => { jump.turn = String(turn); });
  return link;
}

// Under an assistant reply: the "why" panel and a link to its trace.
export function showMeta(row, why, turn) {
  const meta = el("div", null, "meta");
  if (why) meta.appendChild(whyPanel(why));
  if (turn) meta.appendChild(traceLink(turn));
  if (meta.children.length) row.appendChild(meta);
}
