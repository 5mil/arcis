// Member center + members console screenshots: node shoot-members.mjs STATE OUTDIR
// STATE: {"admin": {user,password}, "member": "<new member username>"} for throwaway test_ accounts (no TOTP).
// The one-time password box is masked in the screenshot.
import puppeteer from "puppeteer-core";
import fs from "fs";
const BASE = process.env.BASE || "http://127.0.0.1:8070/coven/";
const st = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const OUT = process.argv[3] || "/workspace/coven/shots";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const browser = await puppeteer.launch({ executablePath: "/usr/bin/google-chrome", headless: "new", args: ["--no-sandbox", "--disable-dev-shm-usage", "--window-size=1440,1000"] });
const shot = async (page, name) => { await page.screenshot({ path: `${OUT}/${name}.png` }); console.log("shot", name); };
async function login(page, user, pw) {
  await page.goto(BASE, { waitUntil: "networkidle2" }); await page.waitForSelector("#v-login:not([hidden])");
  await page.type("#f-login input[name=username]", user); await page.type("#f-login input[name=password]", pw);
  await page.click("#f-login button[type=submit]"); await sleep(1500);
}
try {
  // ---- admin: member center, add a member, password shown once (masked here)
  const ctxA = await browser.createBrowserContext(); const a = await ctxA.newPage();
  await a.setViewport({ width: 1440, height: 1000 }); a.setDefaultTimeout(30000);
  await login(a, st.admin.user, st.admin.password); await a.waitForSelector("#v-app:not([hidden])");
  await a.evaluate(() => { location.hash = "members"; }); await a.waitForSelector(".mem-add");
  await a.type(".mem-add input[name=user]", st.member); await a.type(".mem-add input[name=display]", "Test Member");
  await a.click(".mem-add button[type=submit]");
  // one-time password: persistent modal dialog (must survive the members list re-render)
  await a.waitForSelector("#pwonce[open]"); await sleep(4000);
  const addOpen = await a.$eval("#pwonce", (d) => d.open);
  let initial = await a.$eval("#pwonce-val", (e) => e.value);
  console.log("add dialog open after re-render:", addOpen, "password length:", initial.length);
  await a.evaluate(() => { const v = document.querySelector("#pwonce-val"); v.dataset.real = v.value; v.value = "\u2022".repeat(24) + "  (masked)"; });
  await sleep(300); await shot(a, "24-member-center");
  await a.evaluate(() => { const v = document.querySelector("#pwonce-val"); v.value = v.dataset.real; });
  await a.keyboard.press("Escape"); await sleep(500);
  console.log("dialog still open after Escape:", await a.$eval("#pwonce", (d) => d.open));
  await a.click("#pwonce-done"); await sleep(500);
  console.log("dialog closed after 'I've saved it':", !(await a.$eval("#pwonce", (d) => d.open)));
  // reset password from the row
  const btn = await a.evaluateHandle((u) => [...document.querySelectorAll(".mem-t tr")].find((tr) => tr.firstChild && tr.firstChild.textContent === u)?.querySelector("button.small:nth-of-type(4)"), st.member);
  const label = await btn.evaluate((b) => b && b.textContent); console.log("row button:", label);
  await btn.click(); await a.waitForSelector("#confirm[open]"); await a.click("#confirm-ok");
  await a.waitForSelector("#pwonce[open]"); await sleep(4000);
  console.log("reset dialog open after re-render:", await a.$eval("#pwonce", (d) => d.open), "title:", await a.$eval("#pwonce-title", (e) => e.textContent));
  initial = await a.$eval("#pwonce-val", (e) => e.value);
  await a.click("#pwonce-done"); await sleep(300);
  // Models view + header indicator
  await a.evaluate(() => { location.hash = "models"; }); await a.waitForSelector(".tiles"); await sleep(1500);
  await shot(a, "27-models");
  await ctxA.close();
  // ---- member: forced change, skip TOTP, members console home
  const ctxM = await browser.createBrowserContext(); const m = await ctxM.newPage();
  await m.setViewport({ width: 1440, height: 1000 }); m.setDefaultTimeout(30000);
  await login(m, st.member, initial); await m.waitForSelector("#v-change:not([hidden])");
  const np = "Shot-" + Math.random().toString(36).slice(2) + Math.random().toString(36).slice(2);
  await m.type("#f-change input[name=current]", initial); await m.type("#f-change input[name=new]", np); await m.type("#f-change input[name=new2]", np);
  await m.click("#f-change button[type=submit]"); await m.waitForSelector("#v-totp:not([hidden])");
  await m.waitForSelector("#totp-later:not([hidden])"); await m.click("#totp-later"); await m.waitForSelector("#v-app:not([hidden])");
  await m.evaluate(() => { location.hash = "home"; }); await m.waitForSelector(".svc"); await sleep(800);
  await shot(m, "25-members-console");
  // ---- member bot chat
  await m.evaluate(() => { location.hash = "bot"; }); await m.waitForSelector(".bot-in"); await sleep(1500);
  await m.type(".bot-in", "Hi Arcis! Which models are running right now, and what can you do for me here?");
  await m.keyboard.press("Enter");
  const t0 = Date.now();
  await sleep(5000);
  while (Date.now() - t0 < 600000) { await sleep(3000); const busy = await m.evaluate(() => !!document.querySelector(".bot-phase")); if (!busy) break; }
  await sleep(2000);
  await m.evaluate(() => { const s = document.querySelector(".bot-msel"); if (s) s.size = 8; });
  await sleep(500); await shot(m, "26-member-bot");
  console.log("chat seconds", Math.round((Date.now() - t0) / 1000));
  await ctxM.close();
} finally { await browser.close(); }
