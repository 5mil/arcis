import * as esbuild from "esbuild";
const common = { bundle: true, jsx: "automatic", alias: { "grok/canvas": "./src/grok-canvas-shim.tsx" }, define: { "process.env.NODE_ENV": '"production"' }, legalComments: "eof", target: "es2020" };
await esbuild.build({ ...common, entryPoints: ["src/entry.tsx"], outfile: "../www/workbenches.js", format: "iife", minify: true });
// Reference build for parity tests: the ORIGINAL canvas files with their pure functions exported.
for (const n of ["psc", "vv"]) {
  await esbuild.build({ ...common, stdin: { contents: `export * from "./src/${n}.canvas.tsx"; export { default } from "./src/${n}.canvas.tsx";`, resolveDir: ".", loader: "tsx" }, outfile: `test/ref-${n}.cjs`, format: "cjs", platform: "node" });
}
console.log("built");
