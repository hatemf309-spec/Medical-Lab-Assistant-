// Optional end-to-end check of frontend/script.js against a RUNNING backend.
// Usage: BASE_OK=http://127.0.0.1:8103 BASE_NOKEY=http://127.0.0.1:8101 node frontend.e2e.mjs
import { JSDOM } from "jsdom";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../frontend");
const html = readFileSync(path.join(root, "index.html"), "utf8").replace(/<script src=.*?<\/script>/, "");
const js = readFileSync(path.join(root, "script.js"), "utf8");
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function boot(base) {
  const dom = new JSDOM(html, { runScripts: "outside-only", pretendToBeVisual: true });
  const { window } = dom;
  window.fetch = (url, opts) => { window.__lastRequest = { url, opts }; return fetch(base + url, opts); };
  window.HTMLElement.prototype.scrollTo = () => {};
  window.eval(js);
  return window;
}

async function waitFor(fn, ms = 5000) {
  const t = Date.now();
  while (Date.now() - t < ms) { if (fn()) return; await sleep(50); }
  throw new Error("timeout waiting for condition");
}

const results = [];
async function test(name, fn) {
  try { await fn(); results.push(["PASS", name]); } catch (e) { results.push(["FAIL", name + " :: " + e.message]); }
}

await test("welcome message + disclaimer shown on load", async () => {
  const w = await boot(process.env.BASE_OK);
  const msgs = w.document.querySelectorAll("#messages .msg");
  assert.equal(msgs.length, 1);
  assert.match(msgs[0].textContent, /educational information only/i);
});

await test("example button -> POST /chat -> AI bubble rendered with markdown + reference link", async () => {
  const w = await boot(process.env.BASE_OK);
  w.document.querySelector(".example").click();
  // loading indicator while waiting
  assert.ok(w.document.getElementById("typing"), "typing indicator should show");
  assert.equal(w.document.getElementById("send-btn").disabled, true);
  await waitFor(() => w.document.querySelectorAll(".msg.ai").length >= 2 && !w.document.getElementById("typing"));
  const req = JSON.parse(w.__lastRequest.opts.body);
  assert.equal(w.__lastRequest.url, "/chat");
  assert.equal(req.message, "What is a CBC test and why is it done?");
  const ai = w.document.querySelectorAll(".msg.ai")[1];
  assert.ok(ai.querySelector("strong"), "bold rendered");
  assert.ok(ai.querySelectorAll("li").length >= 2, "bullets rendered");
  const a = ai.querySelector(".refs a");
  assert.ok(a && a.href.startsWith("https://medlineplus.gov/"), "reference link rendered");
  assert.equal(w.document.getElementById("send-btn").disabled, false);
});

await test("typed message is sent; history grows and is sent on 2nd turn; clear resets", async () => {
  const w = await boot(process.env.BASE_OK);
  const input = w.document.getElementById("input");
  input.value = "What is ESR?";
  w.document.getElementById("chat-form").dispatchEvent(new w.Event("submit", { cancelable: true }));
  await waitFor(() => w.document.querySelectorAll(".msg.ai").length >= 2 && !w.document.getElementById("typing"));
  input.value = "And a CBC?";
  w.document.getElementById("chat-form").dispatchEvent(new w.Event("submit", { cancelable: true }));
  await waitFor(() => w.document.querySelectorAll(".msg.ai").length >= 3 && !w.document.getElementById("typing"));
  assert.equal(JSON.parse(w.__lastRequest.opts.body).history.length, 2);
  w.document.getElementById("clear-btn").click();
  assert.equal(w.document.querySelectorAll("#messages .msg").length, 1);
});

await test("HTML in model output is escaped (no XSS)", async () => {
  const w = await boot(process.env.BASE_OK);
  w.document.getElementById("input").value = "<img src=x onerror=alert(1)> What is ESR?";
  w.document.getElementById("chat-form").dispatchEvent(new w.Event("submit", { cancelable: true }));
  await waitFor(() => w.document.querySelectorAll(".msg.ai").length >= 2);
  assert.equal(w.document.querySelectorAll("#messages img").length, 0);
});

await test("missing API key -> readable error bubble from server detail", async () => {
  const w = await boot(process.env.BASE_NOKEY);
  w.document.querySelector(".example").click();
  await waitFor(() => w.document.querySelector(".msg.error"));
  assert.match(w.document.querySelector(".msg.error").textContent, /GEMINI_API_KEY/);
  assert.equal(w.document.getElementById("send-btn").disabled, false);
});

await test("server unreachable -> friendly network error", async () => {
  const w = await boot("http://127.0.0.1:9");
  w.document.querySelector(".example").click();
  await waitFor(() => w.document.querySelector(".msg.error"));
  assert.match(w.document.querySelector(".msg.error").textContent, /could not reach the server/i);
});

let failed = 0;
for (const [s, n] of results) { console.log(s, "-", n); if (s === "FAIL") failed++; }
console.log(`\n${results.length - failed}/${results.length} passed`);
process.exit(failed ? 1 : 0);
