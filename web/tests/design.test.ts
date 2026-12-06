import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

const ROOT = join(__dirname, "..");
const SOURCES = ["app", "components", "styles"];
// The one accent the shared design system allows (STANDARDS 4.18); every other colour stays grey.
const ACCENT = new Set(["a78bfa", "c4b5fd", "6d28d9", "5b21b6"]);
const PALETTE =
  /\b(?:text|bg|border|outline|decoration|ring|fill|stroke)-(?:red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)-\d/;

function files(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return files(path);
    return /\.(css|tsx?)$/.test(name) ? [path] : [];
  });
}

/** Colours with a hue: hex where the channels differ, or oklch/oklab with a chroma above zero. */
function huedColours(source: string): string[] {
  const hex = [...source.matchAll(/#([0-9a-f]{6}|[0-9a-f]{3})\b/gi)]
    .map((m) => m[1]!.toLowerCase())
    .filter((h) => {
      const c = h.length === 3 ? [...h].map((x) => x + x) : [h.slice(0, 2), h.slice(2, 4), h.slice(4, 6)];
      return new Set(c).size > 1 && !ACCENT.has(h);
    })
    .map((h) => `#${h}`);
  const oklch = [...source.matchAll(/oklch\(\s*[\d.]+%?\s+([\d.]+)/g)]
    .filter((m) => Number(m[1]) > 0)
    .map((m) => m[0]);
  return [...hex, ...oklch];
}

describe("black and white design", () => {
  const all = SOURCES.flatMap((dir) => files(join(ROOT, dir)));

  it("has no colour with a hue in any stylesheet or component", () => {
    for (const file of all) {
      const source = readFileSync(file, "utf8");
      expect(huedColours(source), file).toEqual([]);
      expect(source, file).not.toMatch(PALETTE);
    }
  });

  it("catches a hued colour", () => {
    expect(huedColours("a { color: #f85149; border: oklch(0.7 0.17 65); background: #212121 }")).toEqual([
      "#f85149",
      "oklch(0.7 0.17",
    ]);
  });
});
