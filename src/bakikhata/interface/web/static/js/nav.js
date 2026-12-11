// Three screens, hash-routed. A screen has activate() and deactivate(); pollers start and stop there.
import { $ } from "./dom.js";

const NAMES = ["chat", "khata", "obs"];

export function initNav(screens) {
  let current = null;
  const show = () => {
    const wanted = location.hash.slice(1);
    const name = NAMES.includes(wanted) ? wanted : "chat";
    if (name === current) return;
    if (current) screens[current].deactivate();
    current = name;
    NAMES.forEach((n) => {
      $("screen-" + n).hidden = n !== name;
      const link = document.querySelector(`[data-screen="${n}"]`);
      if (n === name) link.setAttribute("aria-current", "page"); else link.removeAttribute("aria-current");
    });
    screens[name].activate();
  };
  window.addEventListener("hashchange", show);
  show();
}
