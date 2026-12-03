import puppeteer from "puppeteer-core";
import fs from "fs";
import crypto from "crypto";

const BASE = process.env.BASE || "https://www.fizz.beer/coven/";
const state = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const OUT = process.argv[3] || "/workspace/coven/shots";

function totp(secret, t = Date.now()) {
  const key = Buffer.from(base32dec(secret));
  const ctr = Math.floor(t / 1000 / 30);
  const buf = Buffer.alloc(8); buf.writeUInt32BE(Math.floor(ctr / 2 ** 32), 0); buf.writeUInt32BE(ctr >>> 0, 4);
  const hmac = crypto.createHmac("sha1", key).update(buf).digest();
  const off = hmac[hmac.length - 1] & 0xf;
  const code = ((hmac[off] & 0x7f) << 24 | hmac[off + 1] << 16 | hmac[off + 2] << 8 | hmac[off + 3]) % 1e6;
  return String(code).padStart(6, "0");
}
function base32dec(s) {
  const A = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"; let bits = "", out = [];
  for (const c of s.replace(/=+$/, "").toUpperCase()) bits += A.indexOf(c).toString(2).padStart(5, "0");
  for (let i = 0; i + 8 <= bits.length; i += 8) out.push(parseInt(bits.slice(i, i + 8), 2));
  return out;
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function clickText(page, selector, text) {
  const ok = await page.evaluate((sel, t) => {
    const els = [...document.querySelectorAll(sel)];
    const el = els.find((e) => e.textContent.trim().toLowerCase().includes(t.toLowerCase()) && e.offsetParent !== null);
    if (el) { el.click(); return true; } return false;
  }, selector, text);
  return ok;
}

const shots = [];
async function shot(page, name, fullPage = false) { const p = `${OUT}/${name}.png`; await page.screenshot({ path: p, fullPage }); shots.push(name); console.log("shot", name); }

const browser = await puppeteer.launch({ executablePath: "/usr/bin/google-chrome", headless: "new",
  args: ["--no-sandbox", "--disable-dev-shm-usage", "--window-size=1440,1600"] });
const page = await browser.newPage();
await page.setViewport({ width: 1440, height: 1600, deviceScaleFactor: 1 });
page.setDefaultTimeout(30000);
try {
  await page.goto(BASE, { waitUntil: "networkidle2" });
  await page.waitForSelector("#v-login:not([hidden])");
  await page.type('#f-login input[name=username]', state.user);
  await page.type('#f-login input[name=password]', state.password);
  await page.type('#f-login input[name=code]', totp(state.secret));
  await page.click('#f-login button[type=submit]');
  await page.waitForSelector("#v-app:not([hidden])", { timeout: 30000 });
  await sleep(1500);

  // PSC static workbench
  await page.evaluate(() => { location.hash = "wb-psc"; });
  await sleep(2500); await shot(page, "10-workbench-psc-static");

  // PSC -> Arcis research -> Literature Q&A, enable deep + show model pickers
  await clickText(page, ".wb-seg-b", "Arcis research"); await sleep(1200);
  await clickText(page, ".wb-seg-b", "Literature Q&A"); await sleep(1200);
  await page.evaluate(() => { const c = document.querySelector('.wb-toggle input[type=checkbox]'); if (c && !c.checked) { c.click(); } const d = document.querySelector('details.wb-mpd'); if (d) d.open = true; });
  await sleep(1000); await shot(page, "11-workbench-psc-research-deep-pickers");
  if (await clickText(page, "button", "open")) { await sleep(3500); await shot(page, "11b-workbench-psc-deep-result", true); }

  // PSC -> New methods catalog
  await clickText(page, ".wb-seg-b", "New methods"); await sleep(2500);
  await shot(page, "12-workbench-methods-catalog");

  // VV static workbench
  await page.evaluate(() => { location.hash = "wb-vv"; });
  await sleep(2500); await shot(page, "13-workbench-vv-static");

  // VV -> Arcis research -> open a saved deep result
  await clickText(page, ".wb-seg-b", "Arcis research"); await sleep(1200);
  await clickText(page, ".wb-seg-b", "Literature Q&A"); await sleep(1500);
  const opened = await clickText(page, "button", "open");
  if (opened) { await sleep(3500); await shot(page, "14-workbench-vv-deep-result", true); }
  else { await shot(page, "14-workbench-vv-research"); }

  // VV -> Library
  await clickText(page, ".wb-seg-b", "Library"); await sleep(1200);
  await page.evaluate(() => { const i = document.querySelector('.wb-rq input'); if (i) i.value = "PIEZO1"; });
  await clickText(page, "button", "Search library"); await sleep(2500);
  await shot(page, "15-workbench-vv-library");

  console.log("SHOTS_OK", shots.join(","));
} catch (e) {
  console.error("SHOOT_ERROR", e.message);
  try { await shot(page, "error-state"); } catch (_) {}
  process.exitCode = 1;
} finally {
  await browser.close();
}
