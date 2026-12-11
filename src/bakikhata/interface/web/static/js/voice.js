// Recording: MediaRecorder chunks, a level meter, a timer with a hard stop, and live partial text.
import { $, bn, api } from "./dom.js";
import { startMeter } from "./meter.js";
import { tag } from "./i18n.js";
import { showRecording } from "./audio_bar.js";

const MAX_MS = 9500; // hard stop, just under the server's 10 s cap
const PARTIAL_MS = 2000;
let session = null;
let starting = false;

const clock = (ms) => "০:" + bn(String(Math.min(10, Math.floor(ms / 1000))).padStart(2, "0"));

export async function fetchPartial(blob) {
  try {
    const { ok, status, body } = await api("/api/voice/partial", {
      method: "POST", headers: { "Content-Type": blob.type }, body: blob,
    });
    if (!ok) return { text: "", busy: body.error === "busy", status, error: body.error };
    return { text: typeof body.text === "string" ? body.text.trim() : "", busy: Boolean(body.busy), status };
  } catch {
    return null; // partial text is a nicety; failures stay silent
  }
}

function blobOf(s) {
  return new Blob(s.chunks, { type: s.recorder.mimeType || "audio/webm" });
}

async function pollPartial(s, hooks) {
  if (s.inflight || !s.chunks.length) return;
  s.inflight = fetchPartial(blobOf(s));
  const result = await s.inflight;
  s.inflight = null;
  if (result && !result.busy && result.text && !s.stopped) {
    s.draft = result.text;
    hooks.onDraft(result.text);
  }
}

function tickTimer(s) {
  const ms = Date.now() - s.began;
  $("timer").textContent = clock(ms) + " / " + clock(10000);
  if (ms >= MAX_MS) stop();
}

function teardown(s) {
  s.stopped = true;
  clearInterval(s.partialTimer);
  clearInterval(s.clockTimer);
  s.stopMeter();
  s.stream.getTracks().forEach((track) => track.stop());
  $("record").setAttribute("aria-pressed", "false");
  tag($("record-label"), "voice.speak");
  session = null;
}

async function begin(hooks) {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  try {
    const recorder = new MediaRecorder(stream);
    const s = { stream, recorder, chunks: [], draft: "", inflight: null, began: Date.now(), stopped: false };
    recorder.addEventListener("dataavailable", (e) => { if (e.data.size) s.chunks.push(e.data); });
    recorder.addEventListener("stop", () => {
      const done = { blob: blobOf(s), draft: s.draft, inflight: s.inflight };
      teardown(s);
      hooks.onStop(done);
    });
    recorder.start(250);
    showRecording();
    $("record").setAttribute("aria-pressed", "true");
    tag($("record-label"), "voice.stop");
    s.stopMeter = startMeter(stream, $("wave"));
    s.clockTimer = setInterval(() => tickTimer(s), 100);
    s.partialTimer = setInterval(() => pollPartial(s, hooks), PARTIAL_MS);
    tickTimer(s);
    session = s;
  } catch (error) {
    stream.getTracks().forEach((track) => track.stop());
    throw error;
  }
}

export function stop() {
  if (session && session.recorder.state !== "inactive") session.recorder.stop();
}

export async function toggle(hooks) {
  if (session) return stop();
  if (starting) return undefined;
  starting = true;
  try {
    await begin(hooks);
  } catch {
    hooks.onError("err.mic");
  }
  starting = false;
  return undefined;
}

export const isRecording = () => session !== null;
