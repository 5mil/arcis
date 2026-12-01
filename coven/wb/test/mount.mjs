import { JSDOM } from "jsdom";
import fs from "fs";
const dom = new JSDOM("<!doctype html><html><body><div id=a></div></body></html>", { pretendToBeVisual: true });
const { window } = dom;
for (const k of ["window","document","HTMLElement","Node","Element","Event","MouseEvent","getComputedStyle","requestAnimationFrame","cancelAnimationFrame"]) global[k]=window[k];
global.window=window; global.document=window.document;
window.requestAnimationFrame = (cb)=>setTimeout(cb,0); window.cancelAnimationFrame=()=>{};
global.requestAnimationFrame = window.requestAnimationFrame;
const code = fs.readFileSync("../www/workbenches.js","utf8");
new Function(code).call(window);
if(!window.CovenWB) throw new Error("CovenWB not exposed");
for (const wb of ["psc","vv"]){
  const el = window.document.createElement("div");
  const un = window.CovenWB.mount(el, wb);
  await new Promise(r=>setTimeout(r,120));
  const txt = el.textContent||"";
  const styleAttrs = el.querySelectorAll("[style]").length;
  console.log(`${wb}: mounted, ${el.querySelectorAll("*").length} nodes, text ${txt.length} chars, inline-style attrs=${styleAttrs}`);
  console.log("   head:", txt.slice(0,110).replace(/\s+/g," "));
  if(typeof un==="function") un();
}
console.log("MOUNT OK");
