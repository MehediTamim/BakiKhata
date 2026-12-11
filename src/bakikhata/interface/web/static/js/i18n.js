// All UI chrome strings live here (bn and en). Data from the server is never translated.
const STORE = "bk.lang";
const bnDict = {
  "brand": "বাকি খাতা", "nav.label": "মূল মেনু", "nav.chat": "কথা", "nav.khata": "খাতা", "nav.obs": "নজরদারি",
  "lang.label": "ভাষা",
  "offline": "ইন্টারনেট নেই; সংযোগ ফিরলে আবার চেষ্টা করুন",
  "chat.title": "কথোপকথন", "chat.empty": "হিসাব বলুন বা লিখুন, যেমন \"রহিম ৫০০ টাকা বাকি নিল\"।",
  "chat.typing": "উত্তর তৈরি হচ্ছে", "chat.why": "কেন এমন হলো?", "chat.choose": "বেছে নিন",
  "chat.placeholder": "কী লিখবেন?", "chat.send": "পাঠান",
  "voice.speak": "কথা বলুন", "voice.stop": "থামুন", "voice.limit": "সর্বোচ্চ ১০ সেকেন্ড",
  "voice.off": "ভয়েস বন্ধ আছে; লিখে চলবে", "voice.warming": "ভয়েস চালু হচ্ছে, একটু অপেক্ষা করুন",
  "voice.unsupported": "এই ব্রাউজারে মাইক চলে না; লিখে চলবে", "voice.checking": "ভয়েস দেখা হচ্ছে…",
  "voice.working": "লেখা তৈরি হচ্ছে", "voice.processing": "চলছে", "voice.retry": "আবার চেষ্টা", "voice.dismiss": "বাদ দিন",
  "voice.busy": "ভয়েস এখন ব্যস্ত, আবার চেষ্টা করুন", "voice.seconds": "{n} সে.", "health.whisper": "ভয়েস মডেল লিখছে…",
  "chat.trace": "ট্রেস দেখুন", "obs.msg": "বার্তা", "obs.nomsg": "বার্তা রাখা হয়নি",
  "obs.nomsgHint": "বার্তা রাখতে সার্ভার BAKIKHATA_TRACE_TEXT=on দিয়ে চালু করুন",
  "obs.search": "বার্তা খুঁজুন", "obs.searchLabel": "বার্তা খুঁজুন", "th.msg": "বার্তা",
  "tier.rules": "নিয়ম", "tier.model": "মডেল", "tier.none": "কোনোটিই নয়",
  "tag.ask": "প্রশ্ন", "tag.refuse": "সম্ভব নয়", "tag.decline": "সম্ভব নয়", "tag.do": "সম্পন্ন",
  "err.wrong": "একটা সমস্যা হয়েছে; খাতা দেখে নিন", "err.noconn": "সংযোগ হয়নি, আবার চেষ্টা করুন",
  "err.rerecord": "ঠিক বোঝা যায়নি, আবার বলুন", "err.mic": "মাইক চালু করা যায়নি",
  "why.tier": "স্তর", "why.guards": "পাহারা", "why.source": "কাস্টমার পাওয়া গেছে",
  "why.failure": "মডেলের সমস্যা", "why.ms": "সময় (মি.সে.)",
  "health.warming": "মডেল চালু হচ্ছে…", "health.llmoff": "মডেল চালু নেই; লিখে চলবে, প্রশ্ন বেশি আসবে",
  "khata.title": "কাস্টমার ও খাতা", "khata.total": "মোট বাকি", "khata.count": "বাকি আছে এমন কাস্টমার",
  "khata.people": "{n} জন", "khata.search": "নাম খুঁজুন", "khata.searchLabel": "কাস্টমার খুঁজুন",
  "khata.pick": "বাঁ দিক থেকে একজন কাস্টমার বেছে নিন; তাঁর খাতা এখানে দেখা যাবে", "khata.none": "কেউ পাওয়া যায়নি", "khata.back": "← ফিরে যান", "khata.ledger": "এন্ট্রির তালিকা, নতুন আগে",
  "khata.empty": "এখনো কোনো এন্ট্রি নেই", "khata.limit": "সীমা", "khata.near": "সীমার কাছে",
  "bal.owes": "বাকি", "bal.advance": "অগ্রিম", "bal.clear": "পরিশোধ",
  "cat.regular": "নিয়মিত", "cat.new": "নতুন", "cat.blocked": "ব্লক",
  "kind.credit": "বাকি", "kind.payment": "জমা", "kind.reversal": "ফেরত (বাতিল)", "kind.customer_added": "নতুন কাস্টমার",
  "note.reverses": "আগের একটি এন্ট্রি ফেরত", "note.reversed": "এটি পরে ফেরত দেওয়া হয়েছে",
  "src.voice": "ভয়েস", "src.text": "লেখা", "note.last": "সর্বশেষ সংরক্ষিত",
  "obs.title": "নজরদারি", "obs.err": "টার্নের তথ্য পাওয়া যায়নি", "obs.health": "অবস্থা",
  "obs.stats": "সময় ও গণনা", "obs.latency": "সাম্প্রতিক টার্নের সময়", "obs.mix": "নিয়ম বনাম মডেল",
  "obs.turns": "সাম্প্রতিক টার্ন", "obs.empty": "এখনো কোনো টার্ন নেই",
  "obs.guards": "গার্ড কতবার কাজ করেছে", "obs.noguards": "এখনো কোনো গার্ড কাজ করেনি", "obs.pick": "বাঁ দিক থেকে একটি টার্ন বেছে নিন",
  "obs.nopath": "এই টার্নের ধাপের তথ্য পাওয়া যায়নি", "obs.steps": "ধাপ", "obs.spans": "সময়ের ভাগ", "obs.raw": "কাঁচা তথ্য",
  "obs.nomatch": "ফিল্টারে কিছু মেলেনি", "obs.budget": "বাজেট ছাড়িয়েছে", "obs.nospans": "সময়ের তথ্য নেই",
  "filter.route": "রুট", "filter.tier": "স্তর", "filter.outcome": "ফলাফল", "filter.all": "সব", "stat.guards": "গার্ড কাজ করেছে",
  "st.used": "ব্যবহৃত", "st.fired": "কাজ করেছে", "st.passed": "পার হয়েছে", "st.blocked": "আটকেছে", "st.skipped": "বাদ", "st.unknown": "অজানা",
  "tile.llm": "ভাষা মডেল", "tile.speech": "ভয়েস", "tile.khata": "খাতা",
  "status.ready": "প্রস্তুত", "status.warming": "চালু হচ্ছে", "status.offline": "বন্ধ", "status.unknown": "জানা নেই",
  "stat.p50": "মাঝারি (p50)", "stat.p95": "ধীর (p95)", "stat.turns": "টার্ন", "stat.failures": "ব্যর্থ",
  "stat.calls": "মডেল কল", "stat.hits": "ক্যাশ হিট", "unit.ms": "মি.সে.", "cached": "ক্যাশ",
  "th.details": "বিস্তারিত", "th.source": "কীভাবে", "th.time": "সময়", "th.route": "রুট", "th.tier": "স্তর", "th.intent": "উদ্দেশ্য",
  "th.ms": "মি.সে.", "th.calls": "মডেল কল", "th.outcome": "ফলাফল", "expand": "বিস্তারিত দেখান",
  "chart.aria": "সাম্প্রতিক {n}টি টার্নের সময়, সর্বোচ্চ {max} মি.সে.", "chart.none": "তথ্য নেই",
};
const enDict = {
  "brand": "Baki Khata", "nav.label": "Main menu", "nav.chat": "Chat", "nav.khata": "Ledger", "nav.obs": "Monitoring",
  "lang.label": "Language",
  "offline": "You are offline; try again when the connection is back",
  "chat.title": "Conversation", "chat.empty": "Speak or type an entry, for example \"Rahim took 500 taka on credit\".",
  "chat.typing": "Preparing a reply", "chat.why": "Why this reply?", "chat.choose": "Choose",
  "chat.placeholder": "Type a message", "chat.send": "Send",
  "voice.speak": "Speak", "voice.stop": "Stop", "voice.limit": "Up to 10 seconds",
  "voice.off": "Voice is off; typing still works", "voice.warming": "Voice is starting, please wait",
  "voice.unsupported": "This browser cannot record; typing still works", "voice.checking": "Checking voice…",
  "voice.working": "Transcribing", "voice.processing": "Working", "voice.retry": "Retry", "voice.dismiss": "Dismiss",
  "voice.busy": "Voice is busy, please retry", "voice.seconds": "{n} s", "health.whisper": "Whisper is transcribing…",
  "chat.trace": "View trace", "obs.msg": "Message", "obs.nomsg": "Message not stored",
  "obs.nomsgHint": "Start the server with BAKIKHATA_TRACE_TEXT=on to keep messages",
  "obs.search": "Search messages", "obs.searchLabel": "Search messages", "th.msg": "Message",
  "tier.rules": "rules", "tier.model": "model", "tier.none": "neither",
  "tag.ask": "Question", "tag.refuse": "Not possible", "tag.decline": "Not possible", "tag.do": "Done",
  "err.wrong": "Something went wrong; check the ledger", "err.noconn": "No connection, please try again",
  "err.rerecord": "Could not understand, please record again", "err.mic": "Could not start the microphone",
  "why.tier": "Tier", "why.guards": "Guards", "why.source": "Customer found by",
  "why.failure": "Model problem", "why.ms": "Time (ms)",
  "health.warming": "Model is starting…", "health.llmoff": "Model is off; typing works, more questions will be asked",
  "khata.title": "Customers and ledger", "khata.total": "Total owed", "khata.count": "Customers with dues",
  "khata.people": "{n}", "khata.search": "Search by name", "khata.searchLabel": "Search customers",
  "khata.pick": "Pick a customer on the left to see their khata here", "khata.none": "No customers found", "khata.back": "← Back", "khata.ledger": "Entries, newest first",
  "khata.empty": "No entries yet", "khata.limit": "Limit", "khata.near": "Near limit",
  "bal.owes": "Owes", "bal.advance": "Advance", "bal.clear": "Settled",
  "cat.regular": "Regular", "cat.new": "New", "cat.blocked": "Blocked",
  "kind.credit": "Credit", "kind.payment": "Payment", "kind.reversal": "Reversal", "kind.customer_added": "New customer",
  "note.reverses": "Reverses an earlier entry", "note.reversed": "Later reversed",
  "src.voice": "Voice", "src.text": "Typed", "note.last": "Last saved",
  "obs.title": "Monitoring", "obs.err": "Turn data is not available", "obs.health": "Status",
  "obs.stats": "Timing and counts", "obs.latency": "Latency of recent turns", "obs.mix": "Rules vs model",
  "obs.turns": "Recent turns", "obs.empty": "No turns yet",
  "obs.guards": "Guards fired", "obs.noguards": "No guard has fired yet", "obs.pick": "Pick a turn on the left",
  "obs.nopath": "Trace detail is not available for this turn", "obs.steps": "Steps", "obs.spans": "Timing", "obs.raw": "Raw fields",
  "obs.nomatch": "Nothing matches the filter", "obs.budget": "Over budget", "obs.nospans": "No timing data",
  "filter.route": "Route", "filter.tier": "Tier", "filter.outcome": "Outcome", "filter.all": "All", "stat.guards": "Guards fired",
  "st.used": "Used", "st.fired": "Fired", "st.passed": "Passed", "st.blocked": "Blocked", "st.skipped": "Skipped", "st.unknown": "Unknown",
  "tile.llm": "Language model", "tile.speech": "Speech", "tile.khata": "Ledger",
  "status.ready": "Ready", "status.warming": "Starting", "status.offline": "Offline", "status.unknown": "Unknown",
  "stat.p50": "Median (p50)", "stat.p95": "Slow (p95)", "stat.turns": "Turns", "stat.failures": "Failures",
  "stat.calls": "Model calls", "stat.hits": "Cache hits", "unit.ms": "ms", "cached": "cached",
  "th.details": "Details", "th.source": "Input", "th.time": "Time", "th.route": "Route", "th.tier": "Tier", "th.intent": "Intent",
  "th.ms": "ms", "th.calls": "Model calls", "th.outcome": "Outcome", "expand": "Show details",
  "chart.aria": "Latency of the last {n} turns, max {max} ms", "chart.none": "No data",
};
const DICT = { bn: bnDict, en: enDict };
let lang = "bn";
try { if (localStorage.getItem(STORE) === "en") lang = "en"; } catch { /* storage blocked: default Bangla */ }

export const getLang = () => lang;

export function t(key, vars) {
  let text = DICT[lang][key] ?? DICT.bn[key] ?? key;
  Object.entries(vars || {}).forEach(([name, value]) => { text = text.replace("{" + name + "}", value); });
  return text;
}

// Sets an element's key so that a language switch retranslates it.
export function tag(node, key, attr) {
  node.setAttribute(attr ? "data-i18n-" + attr : "data-i18n", key);
  if (attr) node.setAttribute(attr, t(key)); else node.textContent = t(key);
  return node;
}

export function applyI18n(root) {
  const scope = root || document;
  scope.querySelectorAll("[data-i18n]").forEach((n) => { n.textContent = t(n.dataset.i18n); });
  ["placeholder", "aria-label", "title"].forEach((attr) => {
    scope.querySelectorAll(`[data-i18n-${attr}]`).forEach((n) => n.setAttribute(attr, t(n.getAttribute("data-i18n-" + attr))));
  });
  document.documentElement.lang = lang;
  document.title = t("brand");
}

export function setLang(next, onChange) {
  lang = next;
  try { localStorage.setItem(STORE, next); } catch { /* storage blocked */ }
  applyI18n();
  document.querySelectorAll("[data-lang]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.lang === lang)));
  if (onChange) onChange(lang);
}
