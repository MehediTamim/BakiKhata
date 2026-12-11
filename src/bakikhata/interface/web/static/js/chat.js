// The chat screen: composer, turns through /api/messages, voice text through /api/voice/partial, voice hooks.
import { $, api, bus } from "./dom.js";
import { addMessage, setTyping, showChoices, showMeta, clearChoices, lockChoices } from "./thread.js";
import { toggle, isRecording } from "./voice.js";
import { voiceHooks, isTranscribing, takeSource, forgetVoice } from "./chat_voice.js";
import { initAudioBar } from "./audio_bar.js";
import { rememberTurn } from "./turn_text.js";
import { t } from "./i18n.js";
import { voiceAvailable } from "./health.js";
const state = { turn: null, busy: false };
const blocked = () => state.busy || isTranscribing();

function setBusy(busy) {
  state.busy = busy;
  $("send").disabled = busy;
  $("record").disabled = busy ? !isRecording() : !voiceAvailable();
  setTyping(busy);
}

function handleReply({ ok, status, body }, sent) {
  if (!ok || typeof body.text !== "string") {
    const text = status === 422 && !body.text ? t("err.rerecord") : body.text || t("err.wrong");
    clearChoices();
    addMessage("bot", text, "system");
    return;
  }
  if (body.heard) addMessage("user", body.heard, "heard");
  const row = addMessage("bot", body.text, body.behaviour);
  state.turn = body.turn;
  rememberTurn(body.turn, sent);
  showMeta(row, body.why, body.turn);
  showChoices(row, body.choices || [], tap);
  if (body.behaviour === "do") bus.dispatchEvent(new Event("khata:changed"));
}

async function turn(request, shownText) {
  if (shownText) addMessage("user", shownText);
  setBusy(true);
  try {
    let reply = await api(request.path, request.init);
    if (reply.status === 503 && reply.body.error === "busy") { // a partial may still hold the model
      await new Promise((r) => setTimeout(r, 1000));
      reply = await api(request.path, request.init);
    }
    handleReply(reply, shownText);
  } catch {
    clearChoices();
    addMessage("bot", t("err.noconn"), "system");
  }
  setBusy(false);
  if (!document.querySelector("#conversation .choices")) $("message").focus();
}

const textRequest = (payload) => ({
  path: "/api/messages",
  init: { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) },
});

function tap(choice) {
  lockChoices();
  return turn(textRequest({ text: choice, turn: state.turn }), choice);
}

function submitTyped() {
  const input = $("message");
  const text = input.value.trim();
  if (!text || blocked()) return;
  input.value = "";
  autosize();
  clearChoices();
  turn(textRequest({ text, source: takeSource() }), text);
}

function autosize() {
  const input = $("message");
  input.style.height = "auto";
  const frame = input.offsetHeight - input.clientHeight;
  input.style.height = Math.min(input.scrollHeight + frame, 140) + "px";
}

function keyHandler(event) {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    submitTyped();
  }
}

export function initChat() {
  $("composer").addEventListener("submit", (e) => { e.preventDefault(); submitTyped(); });
  $("message").addEventListener("keydown", keyHandler);
  $("message").addEventListener("input", () => { if (!$("message").value.trim()) forgetVoice(); autosize(); });
  initAudioBar();
  $("record").addEventListener("click", () => { if (voiceAvailable() && (!blocked() || isRecording())) toggle(voiceHooks(autosize)); });
}

export const chatScreen = { activate() { $("message").focus({ preventScroll: true }); }, deactivate() {} };
