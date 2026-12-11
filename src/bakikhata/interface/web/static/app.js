// Entry point: wires the three screens, the language switch and the health line.
import { initChat, chatScreen } from "./js/chat.js";
import { initHealth, renderStatus } from "./js/health.js";
import { initNav } from "./js/nav.js";
import { khataScreen } from "./js/khata.js";
import { obsScreen } from "./js/obs.js";
import { bus } from "./js/dom.js";
import { applyI18n, getLang, setLang } from "./js/i18n.js";

function initLanguage() {
  applyI18n();
  document.querySelectorAll("[data-lang]").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.lang === getLang()));
    button.addEventListener("click", () => setLang(button.dataset.lang, () => {
      renderStatus();
      bus.dispatchEvent(new Event("lang:changed"));
    }));
  });
}

initLanguage();
initChat();
initHealth();
initNav({ chat: chatScreen, khata: khataScreen, obs: obsScreen });
