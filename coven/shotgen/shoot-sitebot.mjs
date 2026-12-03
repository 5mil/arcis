// Members console: site-tool confirm transcript. node shoot-sitebot.mjs STATE OUTDIR
// STATE: {"user","password","conv?"} of a throwaway test_ member (no TOTP). Never log the password.
import puppeteer from "puppeteer-core";
import fs from "fs";
const st = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const OUT = process.argv[3] || "/workspace/coven/shots";
const BASE = process.env.BASE || "https://www.fizz.beer/coven/";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const browser = await puppeteer.launch({
  executablePath: "/usr/bin/google-chrome", headless: "new",
  args: ["--no-sandbox", "--disable-dev-shm-usage", "--window-size=1440,1000",
         "--host-resolver-rules=MAP www.fizz.beer OLD_VPS, MAP fizz.beer OLD_VPS"]
});
const page = await browser.newPage();
await page.setViewport({ width: 1440, height: 1000 });
page.setDefaultTimeout(30000);
await page.goto(BASE, { waitUntil: "networkidle2" });
await page.waitForSelector("input[name=username]");
await page.type("input[name=username]", st.user);
await page.type("input[name=password]", st.password);
await page.click("#f-login button[type=submit], button[type=submit]");
await page.waitForSelector("#v-app:not([hidden])", { timeout: 20000 });
await sleep(800);
await page.evaluate(() => { location.hash = "bot"; });
await sleep(1500);
if (st.conv || st.title) {
  await page.evaluate((cid, title) => {
    const nodes = [...document.querySelectorAll("[data-id], .bot-conv, li, button, a")];
    const hit = nodes.find((n) => (cid && n.getAttribute("data-id") === cid) || (title && (n.textContent || "").includes(title)));
    if (hit) hit.click();
  }, st.conv || "", st.title || "Paper buy BTC");
  await sleep(1500);
}
const name = process.env.SHOT_NAME || "33-bot-site-confirm";
await page.screenshot({ path: `${OUT}/${name}.png` });
console.log("shot", name);
await browser.close();
