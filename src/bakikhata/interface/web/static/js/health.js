// The nav's status line, the offline banner, and the always-visible mic button's state.
import { $, api, el } from "./dom.js";
import { t, tag } from "./i18n.js";

let timer = null;
let components = [];
let voiceOk = false;
let working = false; // Whisper is transcribing: the mic stays locked and the sidebar says so

export const voiceAvailable = () => voiceOk;

export function setWorking(on) {
  working = on;
  renderStatus();
}

function voiceReason(list) {
  if (!window.MediaRecorder) return "voice.unsupported";
  const speech = list.find((c) => c.name === "speech");
  if (!speech) return "voice.checking";
  if (speech.readiness === "ready") return null;
  return speech.readiness === "warming" ? "voice.warming" : "voice.off";
}

function renderVoice(list) {
  const reason = voiceReason(list);
  voiceOk = reason === null;
  const button = $("record");
  button.disabled = !voiceOk || working;
  const note = $("voice-note");
  note.hidden = voiceOk;
  if (voiceOk) {
    button.removeAttribute("title");
    button.removeAttribute("data-i18n-title");
  } else {
    tag(button, reason, "title");
    tag(note, reason);
  }
}

export function renderStatus() {
  const llm = components.find((c) => c.name === "llm") || {};
  const parts = [];
  if (working) parts.push(t("health.whisper"));
  if (llm.readiness === "warming") parts.push(t("health.warming"));
  if (llm.readiness === "offline") parts.push(t("health.llmoff"));
  const hints = components.filter((c) => c.hint).map((c) => c.hint);
  $("health").replaceChildren(...parts.map((text) => el("span", text)), ...hints.map((h) => el("small", h)));
  renderVoice(components);
}

async function check() {
  clearTimeout(timer);
  let again = true;
  try {
    const { ok, body } = await api("/api/health");
    if (ok && Array.isArray(body.components)) {
      components = body.components;
      renderStatus();
      again = components.some((c) => c.readiness === "warming");
    }
  } catch { /* the server may still be starting */ }
  if (again) timer = setTimeout(check, 3000);
}

export function initHealth() {
  const showOnline = () => { $("offline").hidden = navigator.onLine; };
  window.addEventListener("online", () => { showOnline(); check(); });
  window.addEventListener("offline", showOnline);
  showOnline();
  renderStatus();
  check();
}
