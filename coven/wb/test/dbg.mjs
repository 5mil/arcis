import * as esbuild from "esbuild";
import { pathToFileURL } from "url";
async function load(n){const o=`test/b-${n}.mjs`;await esbuild.build({entryPoints:[`test/lib-${n}.ts`],outfile:o,bundle:true,format:"esm",platform:"node",logLevel:"error"});return import(pathToFileURL(o).href+`?t=${Date.now()}`);}
const psc=await load("psc");
const spacer20="ACGTACGTACGTACGTACGT";
const site=spacer20+"GAT";
console.log("site:",site,"len",site.length);
console.log(JSON.stringify(psc.findGuides(site,"NRN").filter(h=>h.strand==="+").slice(0,5),null,0));
