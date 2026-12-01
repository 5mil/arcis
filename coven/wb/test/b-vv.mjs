// test/lib-vv.ts
var PAMS = {
  ngg: { label: "SpCas9 NGG", re: /[ACGT]GG/, len: 20, pamLen: 3, threePrime: true },
  ng: { label: "SpCas9-NG", re: /[ACGT]G/, len: 20, pamLen: 2, threePrime: true },
  nngrrt: { label: "SaCas9 NNGRRT", re: /[ACGT][ACGT]G[AG][AG]T/, len: 21, pamLen: 6, threePrime: true },
  tttv: { label: "Cas12a TTTV", re: /TTT[ACG]/, len: 23, pamLen: 4, threePrime: false },
  // SpRY near-PAMless SpCas9 variant; relaxed NRN (>NYN) PAM. Walton et al., Science 2020 (PMID 32217751).
  nrn: { label: "SpRY NRN (near-PAMless)", re: /[ACGT][AG][ACGT]/, len: 20, pamLen: 3, threePrime: true }
};
function rc(s) {
  const m = { A: "T", C: "G", G: "C", T: "A", N: "N" };
  return s.split("").reverse().map((c) => m[c] || "N").join("");
}
function gc(s) {
  const n = s.split("").filter((c) => c === "G" || c === "C").length;
  return s.length ? 100 * n / s.length : 0;
}
function heuristic(spacer) {
  const g = gc(spacer);
  let s = 100 - Math.abs(g - 50) * 1.4;
  if (/TTTT/.test(spacer)) s -= 25;
  if (/(A{5}|C{5}|G{5}|T{5})/.test(spacer)) s -= 15;
  const last = spacer.slice(-1);
  if (last === "G" || last === "C") s += 5;
  return Math.max(0, Math.min(100, Math.round(s)));
}
function findGuides(seq, key) {
  const cfg = PAMS[key];
  const out = [];
  const scan = (s, strand) => {
    for (let i = 0; i + cfg.pamLen <= s.length; i++) {
      const pam = s.slice(i, i + cfg.pamLen);
      if (!cfg.re.test(pam) || !new RegExp("^" + cfg.re.source + "$").test(pam)) continue;
      let spacer = "";
      let start = 0;
      if (cfg.threePrime) {
        if (i < cfg.len) continue;
        spacer = s.slice(i - cfg.len, i);
        start = i - cfg.len;
      } else {
        if (i + cfg.pamLen + cfg.len > s.length) continue;
        spacer = s.slice(i + cfg.pamLen, i + cfg.pamLen + cfg.len);
        start = i + cfg.pamLen;
      }
      if (/[^ACGT]/.test(spacer)) continue;
      const pos = strand === "+" ? start + 1 : s.length - start - spacer.length + 1;
      out.push({ spacer, pam, pos, strand, gc: Math.round(gc(spacer)), score: heuristic(spacer) });
    }
  };
  scan(seq, "+");
  scan(rc(seq), "-");
  return out.sort((a, b) => b.score - a.score).slice(0, 40);
}
export {
  findGuides,
  gc,
  heuristic,
  rc
};
