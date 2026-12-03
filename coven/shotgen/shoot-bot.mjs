// Arcis bot panel screenshots: node shoot-bot.mjs STATE OUTDIR [names...]
import puppeteer from "puppeteer-core";
import fs from "fs";
import crypto from "crypto";
const BASE = process.env.BASE || "http://127.0.0.1:8070/coven/";
const state = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const OUT = process.argv[3] || "/workspace/coven/shots";
const WANT = process.argv.slice(4);
function base32dec(s) { const A = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"; let bits = "", out = []; for (const c of s.replace(/=+$/, "").toUpperCase()) bits += A.indexOf(c).toString(2).padStart(5, "0"); for (let i = 0; i + 8 <= bits.length; i += 8) out.push(parseInt(bits.slice(i, i + 8), 2)); return out; }
function totp(secret, t = Date.now()) { const key = Buffer.from(base32dec(secret)); const ctr = Math.floor(t / 1000 / 30); const buf = Buffer.alloc(8); buf.writeUInt32BE(Math.floor(ctr / 2 ** 32), 0); buf.writeUInt32BE(ctr >>> 0, 4); const hm = crypto.createHmac("sha1", key).update(buf).digest(); const off = hm[hm.length - 1] & 0xf; return String(((hm[off] & 0x7f) << 24 | hm[off + 1] << 16 | hm[off + 2] << 8 | hm[off + 3]) % 1e6).padStart(6, "0"); }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const want = (n) => !WANT.length || WANT.includes(n);
await sleep((31 - (Math.floor(Date.now() / 1000) % 30)) * 1000);   // fresh TOTP step (replay protection)
const browser = await puppeteer.launch({ executablePath: "/usr/bin/google-chrome", headless: "new", args: ["--no-sandbox", "--disable-dev-shm-usage", "--window-size=1440,1300"] });
const page = await browser.newPage();
await page.setViewport({ width: 1440, height: 1300, deviceScaleFactor: 1 });
page.setDefaultTimeout(30000);
const shot = async (name, full = false) => { await page.screenshot({ path: `${OUT}/${name}.png`, fullPage: full }); console.log("shot", name); };
const openConv = async (pred) => page.evaluate((p) => { const el = [...document.querySelectorAll(".bot-ci")].find((e) => new RegExp(p, "i").test(e.textContent)); if (el) { el.click(); return true; } return false; }, pred);
try {
  await page.goto(BASE, { waitUntil: "networkidle2" });
  await page.waitForSelector("#v-login:not([hidden])");
  await page.type("#f-login input[name=username]", state.user);
  await page.type("#f-login input[name=password]", state.password);
  await page.type("#f-login input[name=code]", totp(state.secret));
  await page.click("#f-login button[type=submit]");
  try { await page.waitForSelector("#v-app:not([hidden])"); } catch (e) { console.log("login status:", await page.$eval("#status", (e) => e.textContent)); throw e; }
  await page.evaluate(() => { location.hash = "bot"; });
  try { await page.waitForSelector(".bot-ci"); } catch (e) { await shot("debug-bot"); console.log(await page.$eval("#panel", (e) => e.textContent.slice(0, 400))); throw e; } await sleep(1500);
  if (want("16-arcis-bot-chat")) {
    await openConv("use your tools|which local models"); await sleep(2000);
    await page.evaluate(() => document.querySelectorAll(".bot-tool").forEach((d, i) => { if (i === 0) d.open = true; }));
    await sleep(500); await shot("16-arcis-bot-chat");
  }
  if (want("17-arcis-bot-medical") || want("17b-arcis-bot-medical-result")) {
    await openConv("norucholic|norUDCA|med"); await sleep(4000);
    if (want("17-arcis-bot-medical")) await shot("17-arcis-bot-medical");
    if (want("17b-arcis-bot-medical-result")) await shot("17b-arcis-bot-medical-result", true);
  }
  if (want("18-arcis-bot-models")) {
    await page.evaluate(() => [...document.querySelectorAll(".bot-ci")].find((e) => !/med/i.test(e.textContent))?.click()); await sleep(1500);
    await page.evaluate(() => { const s = document.querySelector(".bot-msel"); if (s) { s.size = 12; } });
    await sleep(400); await shot("18-arcis-bot-models");
  }
  if (want("19-bot-memory")) {
    await page.click('.bot-tab[data-v="memory"]'); await page.waitForSelector(".bot-ftab"); await sleep(800);
    await page.type(".bot-msearch", "graphics card for training models"); await sleep(1800); await shot("19-bot-memory");
  }
  if (want("20-bot-routines")) {
    await page.click('.bot-tab[data-v="routines"]'); await page.waitForSelector(".bot-rtab"); await sleep(800);
    await page.evaluate(() => [...document.querySelectorAll(".bot-rform button")].find((b) => /New routine/.test(b.textContent))?.click()); await sleep(1500);
    await shot("20-bot-routines");
  }
} finally { await browser.close(); }
