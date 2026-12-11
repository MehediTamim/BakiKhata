// Voice in the chat: the recording hooks. Transcribing is shown in the audio bar, never as a chat turn.
import { $ } from "./dom.js";
import { fetchPartial } from "./voice.js";
import { setLive, showTranscribing, showReady, showFailure } from "./audio_bar.js";

let transcribing = false;
export const isTranscribing = () => transcribing;
// The input holds the mic's transcript, so Send marks the turn as voice, even after an edit.
let fromVoice = false;
export const forgetVoice = () => { fromVoice = false; };
export const takeSource = () => { const source = fromVoice ? "voice" : "text"; fromVoice = false; return source; };

const wait = (ms) => new Promise((r) => setTimeout(r, ms));

function failureKey(result) {
  if (!result) return "err.noconn";
  if (result.busy) return "voice.busy";
  if (result.error === "voice_off") return "voice.off";
  if (result.error === "warming") return "voice.warming";
  return "err.rerecord";
}

// The final transcript only fills the input; the user reads it and presses Send.
async function transcribe(done, fill) {
  transcribing = true;
  showTranscribing();
  if (done.inflight) await done.inflight; // the final partial call waits for the one in flight
  let result = await fetchPartial(done.blob);
  if (result && result.busy) { await wait(800); result = await fetchPartial(done.blob); }
  transcribing = false;
  const text = (result && !result.busy && result.text) || done.draft;
  if (!text) return showFailure(failureKey(result), () => transcribe(done, fill));
  $("message").value = text;
  fromVoice = true;
  showReady();
  fill();
  return $("message").focus();
}

export const voiceHooks = (fill) => ({
  onDraft: setLive,
  onStop: (done) => { setLive(""); return transcribe(done, fill); },
  onError: (key) => showFailure(key),
});
