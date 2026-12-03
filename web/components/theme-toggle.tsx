"use client";

import { useSyncExternalStore } from "react";

const KEY = "theme";

/** Runs before the page paints, so a visitor who chose light never sees a dark flash. */
export const THEME_SCRIPT = `try{if(localStorage.getItem("${KEY}")==="light")document.documentElement.dataset.theme="light"}catch(e){}`;

function subscribe(onChange: () => void): () => void {
  const observer = new MutationObserver(onChange);
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  return () => observer.disconnect();
}

const isLight = () => document.documentElement.dataset.theme === "light";

/** Dark by default; the button switches to light and remembers the choice in this browser. */
export function ThemeToggle() {
  const light = useSyncExternalStore(subscribe, isLight, () => false);

  const toggle = () => {
    if (light) delete document.documentElement.dataset.theme;
    else document.documentElement.dataset.theme = "light";
    try {
      localStorage.setItem(KEY, light ? "dark" : "light");
    } catch {
      // Storage can be blocked; the switch still applies to this page.
    }
  };

  return (
    <button type="button" className="theme" onClick={toggle} aria-pressed={light} aria-label="Light theme">
      Light<span className="hidden sm:inline">&nbsp;theme</span>
    </button>
  );
}
