
type Locus = { gene: string; snp: string; beta: number; dir: string; ci: string; p: string; source: string; study: string };

const FUKAYA: Locus[] = [
  { gene: "CASZ1", snp: "rs11121615", beta: 0.263, dir: "decrease", ci: "0.23-0.29", p: "4e-65", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "PIEZO1", snp: "rs2911463", beta: 0.174, dir: "decrease", ci: "0.14-0.21", p: "5e-29", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "PPP3R1-AS1", snp: "rs2861819", beta: 0.159, dir: "increase", ci: "0.13-0.19", p: "1e-23", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "STIM2 / TBC1D19", snp: "rs28558138", beta: 0.135, dir: "decrease", ci: "0.11-0.16", p: "5e-19", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "PIEZO1 (2nd signal)", snp: "rs8053350", beta: 0.132, dir: "decrease", ci: "0.10-0.16", p: "7e-19", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "SLC12A2", snp: "rs3101725", beta: 0.143, dir: "decrease", ci: "0.11-0.18", p: "9e-18", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "EBF1", snp: "rs11135046", beta: 0.120, dir: "decrease", ci: "0.091-0.149", p: "3e-16", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "NFATC2", snp: "rs12625547", beta: 0.147, dir: "decrease", ci: "0.11-0.19", p: "7e-13", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "H3C8 / H2BC9 (histone cluster)", snp: "rs7773004", beta: 0.113, dir: "decrease", ci: "0.084-0.142", p: "2e-14", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "KCNJ2", snp: "rs236597", beta: 0.117, dir: "decrease", ci: "0.084-0.15", p: "2e-12", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "GATA2-AS1", snp: "rs7614922", beta: 0.140, dir: "increase", ci: "0.10-0.18", p: "4e-12", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "HDAC7", snp: "rs73107980", beta: 0.110, dir: "increase", ci: "0.077-0.143", p: "8e-11", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "SOX18", snp: "rs816943", beta: 0.094, dir: "decrease", ci: "0.065-0.123", p: "2e-10", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "AGGF1 / CRHBP", snp: "rs247749", beta: 0.099, dir: "increase", ci: "0.066-0.132", p: "9e-9", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "FUT2 / MAMSTR", snp: "rs584768", beta: 0.084, dir: "increase", ci: "0.055-0.113", p: "1e-8", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "LBH", snp: "rs2089657", beta: 0.104, dir: "decrease", ci: "0.067-0.141", p: "2e-8", source: "GCST007225", study: "Fukaya 2018" },
];

const FINN: Locus[] = [
  { gene: "CASZ1", snp: "rs11121615", beta: 0.2388, dir: "decrease", ci: "0.21-0.27", p: "8e-67", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "PIEZO1", snp: "rs2932690", beta: 0.1825, dir: "decrease", ci: "0.16-0.21", p: "1e-39", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "STIM2 / TBC1D19", snp: "rs28558138", beta: 0.1216, dir: "decrease", ci: "0.095-0.148", p: "6e-19", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "EBF1", snp: "rs1432679", beta: 0.120, dir: "decrease", ci: "0.093-0.147", p: "1e-18", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "HDAC7", snp: "rs11168245", beta: 0.1323, dir: "increase", ci: "0.10-0.16", p: "1e-17", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "NFATC2", snp: "rs12625547", beta: 0.1499, dir: "decrease", ci: "0.11-0.19", p: "1e-16", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "PPP3R1", snp: "rs4296409", beta: 0.1182, dir: "increase", ci: "0.09-0.147", p: "6e-16", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "SLC12A2-DT", snp: "rs2250127", beta: 0.1511, dir: "increase", ci: "0.11-0.19", p: "2e-16", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "GJD3 / GJD3-AS1", snp: "rs201955556", beta: 0.4732, dir: "decrease", ci: "0.35-0.59", p: "1e-14", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "GATA2-AS1 / LINC01565", snp: "rs9861608", beta: 0.1926, dir: "increase", ci: "0.13-0.25", p: "6e-11", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "TGFBR3", snp: "rs6662887", beta: 0.0866, dir: "decrease", ci: "0.058-0.115", p: "4e-9", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "TGFB2", snp: "rs192335285", beta: 0.7744, dir: "increase", ci: "0.50-1.05", p: "2e-8", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "KLF2 / EPS15L1", snp: "rs10421742", beta: 0.092, dir: "decrease", ci: "0.059-0.125", p: "3e-8", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "ARHGAP6 (X)", snp: "rs5979390", beta: 0.0788, dir: "decrease", ci: "0.053-0.105", p: "2e-9", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "SRPX (X)", snp: "rs35318931", beta: 0.1524, dir: "decrease", ci: "0.10-0.20", p: "1e-9", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "ABO", snp: "rs635634", beta: 0.0997, dir: "decrease", ci: "0.067-0.132", p: "3e-9", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "FBLN7", snp: "rs2872109", beta: 0.0969, dir: "decrease", ci: "0.067-0.126", p: "1e-10", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "ITGA6", snp: "rs56011402", beta: 0.094, dir: "increase", ci: "0.063-0.125", p: "3e-9", source: "GCST90246234", study: "FinnGen 2023" },
];

const GWAS_URL: Record<string, string> = {
  GCST007225: "https://www.ebi.ac.uk/gwas/api/v2/studies/GCST007225/associations",
  GCST90246234: "https://www.ebi.ac.uk/gwas/api/v2/studies/GCST90246234/associations",
};

const PAMS: Record<string, { label: string; re: RegExp; len: number; pamLen: number; threePrime: boolean }> = {
  ngg: { label: "SpCas9 NGG", re: /[ACGT]GG/, len: 20, pamLen: 3, threePrime: true },
  ng: { label: "SpCas9-NG", re: /[ACGT]G/, len: 20, pamLen: 2, threePrime: true },
  nngrrt: { label: "SaCas9 NNGRRT", re: /[ACGT][ACGT]G[AG][AG]T/, len: 21, pamLen: 6, threePrime: true },
  tttv: { label: "Cas12a TTTV", re: /TTT[ACG]/, len: 23, pamLen: 4, threePrime: false },
  // SpRY near-PAMless SpCas9 variant; relaxed NRN (>NYN) PAM. Walton et al., Science 2020 (PMID 32217751).
  nrn: { label: "SpRY NRN (near-PAMless)", re: /[ACGT][AG][ACGT]/, len: 20, pamLen: 3, threePrime: true },
};

function rc(s: string): string {
  const m: Record<string, string> = { A: "T", C: "G", G: "C", T: "A", N: "N" };
  return s.split("").reverse().map((c) => m[c] || "N").join("");
}

function gc(s: string): number {
  const n = s.split("").filter((c) => c === "G" || c === "C").length;
  return s.length ? (100 * n) / s.length : 0;
}

type Guide = { spacer: string; pam: string; pos: number; strand: string; gc: number; score: number };

function heuristic(spacer: string): number {
  const g = gc(spacer);
  let s = 100 - Math.abs(g - 50) * 1.4;
  if (/TTTT/.test(spacer)) s -= 25;
  if (/(A{5}|C{5}|G{5}|T{5})/.test(spacer)) s -= 15;
  const last = spacer.slice(-1);
  if (last === "G" || last === "C") s += 5;
  return Math.max(0, Math.min(100, Math.round(s)));
}

function findGuides(seq: string, key: string): Guide[] {
  const cfg = PAMS[key];
  const out: Guide[] = [];
  const scan = (s: string, strand: string) => {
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

export { findGuides, rc, gc, heuristic };
