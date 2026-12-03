/**
 * Dark by default. The theme button belongs to the design system's script (`ink.js`), which sets
 * `data-theme` on <html> and remembers the choice under this key. This runs before the page paints,
 * so a visitor who chose light never sees a dark flash.
 */
export const THEME_SCRIPT = `try{if(localStorage.getItem("theme")==="light")document.documentElement.dataset.theme="light"}catch(e){}`;
