// The audio bar above the mic row: recording, transcribing, failed. Not a chat turn; the row below never moves.
import { $, bn } from "./dom.js";
import { t, tag } from "./i18n.js";
import { setWorking } from "./health.js";

let ticker = null;
let onRetry = null;

// A tapped yes must never confirm a write while the user is still talking.
const lockChoices = (on) => document.querySelectorAll("#conversation .choices button").forEach((b) => { b.disabled = on; });

const state = (name) => { $("recorder").dataset.state = name; };

export function showRecording() {
  state("recording");
  $("send").disabled = true; // the draft is live: no sending until the text is final
  $("message").readOnly = true;
  lockChoices(true);
}
export const setLive = (text) => { $("live").textContent = text; };

function lockComposer(on) {
  $("composer").classList.toggle("processing", on);
  $("message").readOnly = on;
  $("send").disabled = on;
  lockChoices(on);
  const mic = $("record");
  mic.classList.toggle("processing", on);
  mic.setAttribute("aria-busy", String(on));
  tag($("record-label"), on ? "voice.processing" : "voice.speak");
  setWorking(on);
}

function tickElapsed(began) {
  const seconds = Math.floor((Date.now() - began) / 1000);
  $("work-timer").textContent = t("voice.seconds", { n: bn(seconds) });
}

export function showTranscribing() {
  const began = Date.now();
  clearInterval(ticker);
  tickElapsed(began);
  ticker = setInterval(() => tickElapsed(began), 500);
  state("working");
  lockComposer(true);
}

function leave() {
  clearInterval(ticker);
  ticker = null;
  lockComposer(false);
}

// Ready: the bar clears and the text sits in the input box.
export function showReady() {
  leave();
  state("idle");
}

export function showFailure(key, retry) {
  leave();
  onRetry = retry || null;
  tag($("fail-text"), key);
  $("fail-retry").hidden = !retry;
  state("failed");
  (retry ? $("fail-retry") : $("fail-dismiss")).focus();
}

export function clearBar() {
  setLive("");
  state("idle");
  $("send").disabled = false;
  $("message").readOnly = false;
  lockChoices(false);
}

export function initAudioBar() {
  $("fail-dismiss").addEventListener("click", () => { clearBar(); $("message").focus(); });
  $("fail-retry").addEventListener("click", () => { const again = onRetry; clearBar(); if (again) again(); });
}
