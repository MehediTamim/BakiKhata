// What the user sent in this browser, by turn id; the fallback when the server keeps no trace text.
const sent = new Map();
const MAX = 200;

export function rememberTurn(turn, text) {
  if (!turn || !text) return;
  sent.set(String(turn), String(text));
  if (sent.size > MAX) sent.delete(sent.keys().next().value);
}

// The message of a trace record: the server's text first, then this browser's memory, else "".
export function messageOf(record) {
  if (typeof record.text === "string" && record.text.trim()) return record.text.trim();
  if (record.turn === undefined || record.turn === null) return "";
  return sent.get(String(record.turn)) || "";
}

// A "trace" link in chat asks the monitoring screen to select this turn.
export const jump = { turn: null };
