// Records the README demo and the walkthrough video against the real app running on fakes.
// Usage: build the web app first (`pnpm --dir ../web build`), then `pnpm record`.
// Outputs: ../assets/demo.gif, ../assets/demo.png, ../docs/walkthrough.mp4
import { execFileSync, spawn } from "node:child_process";
import { mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..");
const OUT = join(HERE, "out");
const API = "http://localhost:8000";
const WEB = "http://localhost:3000";
const SIZE = { width: 1280, height: 720 };
const env = { ...process.env, PYDANTIC_AI_NO_BANNER: "1", GATE_PROVIDER: "fake", NEXT_TELEMETRY_DISABLED: "1" };

const children = [];
function start(cmd, args, cwd, extra = {}) {
  const child = spawn(cmd, args, { cwd, env: { ...env, ...extra }, stdio: "ignore" });
  children.push(child);
}
async function waitFor(url) {
  for (let i = 0; i < 120; i++) {
    try {
      if ((await fetch(url)).ok) return;
    } catch {}
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error(`timed out waiting for ${url}`);
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const gate = (args) =>
  execFileSync("uv", ["run", "--project", "backend", "gate", ...args], { cwd: ROOT, env, encoding: "utf8" });

async function caption(page, text) {
  await page.evaluate((t) => {
    let el = document.getElementById("demo-caption");
    if (!el) {
      el = document.createElement("div");
      el.id = "demo-caption";
      el.style.cssText =
        "position:fixed;left:50%;bottom:28px;transform:translateX(-50%);max-width:80%;z-index:9999;" +
        "background:rgba(20,20,20,.88);color:#fff;font:500 20px/1.4 system-ui,sans-serif;" +
        "padding:12px 20px;border-radius:10px;text-align:center;pointer-events:none";
      document.body.appendChild(el);
    }
    el.textContent = t;
    el.style.display = t ? "block" : "none";
  }, text);
}

async function typeSlowly(page, text) {
  await page.getByLabel("Question").click();
  await page.keyboard.type(text, { delay: 45 });
}

// The page asks "How do I enable HTTP/2?" on load; wait for its cited answer.
async function opening(page) {
  await page.getByRole("button", { name: /Open source 1/ }).first().waitFor();
  await sleep(1200);
}

async function ask(page, question, { typed = true } = {}) {
  if (typed) {
    await typeSlowly(page, question);
    await page.getByRole("button", { name: "Send" }).click();
  } else {
    await page.getByRole("button", { name: question }).click();
  }
  await page.getByRole("button", { name: /Open source 1/ }).last().waitFor();
  await sleep(1200);
}

function gateSlide(comment, headLine, baseLine) {
  const rows = comment
    .split("\n")
    .filter((l) => l.startsWith("| ") && !l.startsWith("| Metric") && !l.startsWith("|---"))
    .map((l) => l.split("|").slice(1, -1).map((c) => c.trim()));
  const cells = rows
    .map((r) => `<tr>${r.map((c, i) => `<td class="${i ? "num" : ""} ${c.includes("❌") ? "bad" : ""}">${c.replace("❌", "(fails)")}</td>`).join("")}</tr>`)
    .join("");
  const verdict = comment.includes("gate failed") ? "failed" : "passed";
  return `<!doctype html><html><head><meta charset="utf-8"><style>
    body{margin:0;background:#0a0a0a;color:#f5f5f5;font:16px/1.5 system-ui,sans-serif;display:flex;justify-content:center;padding:40px}
    .card{width:900px;border:1px solid #2e2e2e;border-radius:24px;background:#141414}
    .head{padding:14px 24px;border-bottom:1px solid #2e2e2e;color:#9a9a9a}
    .body{padding:16px 24px} h3{margin:4px 0 12px;display:flex;align-items:center;gap:10px} table{border-collapse:collapse;width:100%}
    td,th{border-bottom:1px solid #2e2e2e;padding:8px 12px 8px 0} th{text-align:left;color:#9a9a9a;font-weight:500} .num{text-align:right;font-family:ui-monospace,monospace}
    .bad{font-weight:700} pre{background:#0a0a0a;border:1px solid #2e2e2e;padding:12px;border-radius:16px;color:#bdbdbd;font-size:13px;white-space:pre-wrap}
    .x::before{content:"";width:10px;height:10px;border:2px solid #f5f5f5;${verdict === "failed" ? "transform:rotate(45deg)" : "border-radius:50%;background:#f5f5f5"}}
  </style></head><body><div class="card"><div class="head">github-actions commented on this pull request</div>
  <div class="body"><h3 class="x">Retrieval gate ${verdict}</h3>
  <table><tr><th>Metric</th><th class="num">main</th><th class="num">this PR</th><th class="num">Δ</th></tr>${cells}</table>
  <p>A drop of more than 0.020 in any metric fails the gate.</p>
  <pre>$ gate eval            # main\n${baseLine}\n$ gate eval            # this PR: 300-character fixed chunks\n${headLine}</pre></div></div></body></html>`;
}

async function record(name, scenes) {
  const browser = await chromium.launch();
  const dir = join(OUT, name);
  const context = await browser.newContext({ viewport: SIZE, recordVideo: { dir, size: SIZE } });
  const page = await context.newPage();
  await scenes(page);
  await context.close();
  await browser.close();
  const file = readdirSync(dir).find((f) => f.endsWith(".webm"));
  return join(dir, file);
}

async function main() {
  rmSync(OUT, { recursive: true, force: true });
  mkdirSync(OUT, { recursive: true });
  mkdirSync(join(ROOT, "assets"), { recursive: true });
  mkdirSync(join(ROOT, "docs"), { recursive: true });

  const base = gate(["eval", "--out", join(OUT, "base.json")]).trim();
  const head = gate(["eval", "--chunker", "fixed", "--chunk-size", "300", "--out", join(OUT, "head.json")]).trim();
  try {
    gate(["compare", "--base", join(OUT, "base.json"), "--head", join(OUT, "head.json"), "--markdown", join(OUT, "comment.md")]);
  } catch {
    // exit code 1 is the point: this change fails the gate
  }
  writeFileSync(join(OUT, "gate.html"), gateSlide(readFileSync(join(OUT, "comment.md"), "utf8"), head, base));

  start("uv", ["run", "--project", "backend", "uvicorn", "rag_pr_gate.api.app:create_app", "--factory", "--port", "8000"], ROOT);
  start("pnpm", ["start", "-p", "3000"], join(ROOT, "web"));
  await waitFor(`${API}/health`);
  await waitFor(WEB);

  // Short README demo: ask, watch the cited answer stream, open the source passage.
  const short = await record("short", async (page) => {
    await page.goto(WEB);
    await opening(page);
    await page.getByRole("button", { name: /Open source 1/ }).last().click();
    await page.getByLabel("Source passage").waitFor();
    await sleep(2500);
    await ask(page, "What happens when a request times out?");
    await page.getByRole("button", { name: /Open source 1/ }).last().click();
    await sleep(3000);
  });

  // Walkthrough: the chat, the citations, then the gate on a pull request.
  const long = await record("walkthrough", async (page) => {
    await page.goto(WEB);
    await caption(page, "Gatekeeper: a RAG service over the httpx docs, running on deterministic fakes.");
    await sleep(5000);
    await caption(page, "It opens with a question asked. Retrieval is a tool call: dense search in Qdrant plus BM25, fused.");
    await opening(page);
    await sleep(2500);
    await caption(page, "The answer streams in and cites the passage it came from as [1].");
    await sleep(4500);
    await page.getByRole("button", { name: /Open source 1/ }).last().click();
    await caption(page, "Click a citation to open the exact source passage, with its character offsets.");
    await sleep(6000);
    await caption(page, "Every answer goes through the same agent the eval scores.");
    await ask(page, "How can I see which requests are sent, for debugging?");
    await sleep(2500);
    await page.getByRole("button", { name: /Open source 1/ }).last().click();
    await sleep(4000);
    await caption(page, "Citation correctness: does every [n] point at the passage holding the answer?");
    await ask(page, "Can I mount a different transport for a specific domain?");
    await sleep(5000);
    await caption(page, "50 questions, each with a quoted evidence passage. Relevance is a character span, so chunking can change freely.");
    await sleep(7000);
    await page.goto(`file://${join(OUT, "gate.html")}`);
    await caption(page, "Now a pull request changes chunking to 300-character windows.");
    await sleep(5000);
    await caption(page, "The gate runs the eval on main and on the PR, and posts the diff as a comment.");
    await sleep(6000);
    await caption(page, "Recall, MRR and citation correctness dropped by more than 0.02, so the check fails.");
    await sleep(7000);
    await caption(page, "Revert the chunking change and the same check passes. No retrieval change merges unmeasured.");
    await sleep(7000);
    await page.goto(`${WEB}/gate`);
    await caption(page, "The playground shows it on a real pull request: #2 failed on recall@5, then passed.");
    await sleep(7000);
    await page.goto(WEB);
    await caption(page, "make dev · make eval · make gate. Same eval with real models: set GATE_PROVIDER=openai.");
    await sleep(6000);
  });

  for (const child of children) child.kill();

  const ff = (args) => execFileSync("ffmpeg", ["-y", "-loglevel", "error", ...args]);
  const gif = join(ROOT, "assets", "demo.gif");
  ff(["-i", short, "-vf", "fps=10,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer", gif]);
  ff(["-sseof", "-1", "-i", short, "-frames:v", "1", "-vf", "scale=1280:-1", join(ROOT, "assets", "demo.png")]);
  const mp4 = join(ROOT, "docs", "walkthrough.mp4");
  ff(["-i", long, "-c:v", "libx264", "-preset", "slow", "-crf", "30", "-pix_fmt", "yuv420p", "-movflags", "+faststart", mp4]);
  for (const f of [gif, mp4]) console.log(`${f}: ${(statSync(f).size / 1e6).toFixed(2)} MB`);
}

main().catch((error) => {
  for (const child of children) child.kill();
  console.error(error);
  process.exit(1);
});
