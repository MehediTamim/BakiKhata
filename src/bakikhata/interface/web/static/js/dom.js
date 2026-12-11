// Shared helpers. Text only ever reaches the page through textContent.
import { getLang } from "./i18n.js";

export const $ = (id) => document.getElementById(id);
const BN = "০১২৩৪৫৬৭৮৯";
// Digits follow the chosen language.
export const bn = (value) => (getLang() === "bn" ? String(value).replace(/\d/g, (d) => BN[Number(d)]) : String(value));
export const taka = (amount) => "৳" + bn(Math.abs(Number(amount) || 0).toLocaleString("en-IN"));
export const bus = new EventTarget();

export function el(tag, text, className, attrs) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  if (className) node.className = className;
  if (attrs) Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, value));
  return node;
}

export function svg(tag, attrs, className) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  Object.entries(attrs || {}).forEach(([key, value]) => node.setAttribute(key, String(value)));
  if (className) node.setAttribute("class", className);
  return node;
}

export async function api(path, options) {
  const response = await fetch(path, options);
  const body = await response.json().catch(() => ({}));
  return { ok: response.ok, status: response.status, body };
}

export function formatTime(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value === undefined || value === null ? "-" : String(value);
  return bn(date.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", second: "2-digit" }));
}

export function setStatus(node, text) {
  if (node.textContent !== text) node.textContent = text;
}

// Runs fn now and every ms while started; pauses when the tab is hidden.
export function makePoller(fn, ms) {
  let timer = null;
  const tick = async () => {
    if (!document.hidden) {
      try { await fn(); } catch { /* keep the last view; the next tick retries */ }
    }
  };
  const resume = () => { if (!document.hidden && timer !== null) tick(); };
  document.addEventListener("visibilitychange", resume);
  return {
    start() { if (timer === null) { tick(); timer = setInterval(tick, ms); } },
    stop() { clearInterval(timer); timer = null; },
    now: tick,
  };
}
