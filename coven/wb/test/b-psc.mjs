// test/lib-psc.ts
var PAM_INFO = {
  NGG: { label: "SpCas9 NGG", enzyme: "SpCas9", len: 3, spacer: 20, side: "down" },
  NG: { label: "SpCas9-NG", enzyme: "SpCas9-NG", len: 2, spacer: 20, side: "down" },
  NNGRRT: { label: "SaCas9 NNGRRT", enzyme: "SaCas9", len: 6, spacer: 21, side: "down" },
  TTTV: { label: "Cas12a TTTV", enzyme: "AsCas12a / LbCas12a", len: 4, spacer: 23, side: "up" },
  // SpRY near-PAMless SpCas9 variant; relaxed NRN (>NYN) PAM. Walton et al., Science 2020 (PMID 32217751).
  NRN: { label: "SpRY NRN (near-PAMless)", enzyme: "SpRY", len: 3, spacer: 20, side: "down" }
};
var IUPAC = {
  A: "A",
  C: "C",
  G: "G",
  T: "T",
  N: "ACGT",
  R: "AG",
  Y: "CT",
  V: "ACG",
  W: "AT",
  S: "CG",
  K: "GT",
  M: "AC"
};
function matchPam(seq, start, pam) {
  if (start < 0 || start + pam.length > seq.length) return false;
  for (let i = 0; i < pam.length; i++) {
    const allowed = IUPAC[pam[i]];
    if (!allowed || allowed.indexOf(seq[start + i]) === -1) return false;
  }
  return true;
}
function revComp(seq) {
  const map = { A: "T", T: "A", G: "C", C: "G", N: "N" };
  let out = "";
  for (let i = seq.length - 1; i >= 0; i--) out += map[seq[i]] || "N";
  return out;
}
function gcOf(seq) {
  if (!seq.length) return 0;
  let n = 0;
  for (const c of seq) if (c === "G" || c === "C") n++;
  return n / seq.length * 100;
}
function heuristic(spacer) {
  const gc = gcOf(spacer);
  let score = 100;
  score -= Math.abs(gc - 50) * 1.2;
  if (spacer.indexOf("TTTT") !== -1) score -= 30;
  if (/(A{5,}|C{5,}|G{5,}|T{5,})/.test(spacer)) score -= 15;
  if (spacer[spacer.length - 1] === "G") score += 5;
  if (gc > 80 || gc < 20) score -= 20;
  const gcSeed = gcOf(spacer.slice(-8));
  if (gcSeed > 75) score -= 8;
  return Math.max(0, Math.min(100, Math.round(score)));
}
function findGuides(raw, pam) {
  const seq = raw.toUpperCase().replace(/[^ACGTN]/g, "");
  if (seq.length < 25) return [];
  const info = PAM_INFO[pam];
  const hits = [];
  const scan = (strandSeq, strand) => {
    for (let i = 0; i < strandSeq.length; i++) {
      if (!matchPam(strandSeq, i, pam)) continue;
      let spacer = "";
      let pos = 0;
      if (info.side === "down") {
        if (i - info.spacer < 0) continue;
        spacer = strandSeq.slice(i - info.spacer, i);
        pos = i - info.spacer;
      } else {
        if (i + info.len + info.spacer > strandSeq.length) continue;
        spacer = strandSeq.slice(i + info.len, i + info.len + info.spacer);
        pos = i + info.len;
      }
      if (spacer.indexOf("N") !== -1) continue;
      const displayPos = strand === "+" ? pos + 1 : strandSeq.length - pos - spacer.length + 1;
      hits.push({
        spacer,
        pam: strandSeq.slice(i, i + info.len),
        pos: displayPos,
        strand,
        gc: Math.round(gcOf(spacer)),
        score: heuristic(spacer)
      });
    }
  };
  scan(seq, "+");
  scan(revComp(seq), "-");
  return hits.sort((a, b) => b.score - a.score);
}
export {
  findGuides,
  gcOf,
  heuristic,
  matchPam,
  revComp
};
