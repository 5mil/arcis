
type Target = {
  gene: string;
  variant: string;
  or: string;
  orNum: number;
  source: string;
  mechanism: string;
  tissue: string;
  tract: string;
  cls: string;
};

const TARGETS: Target[] = [
  {
    gene: "HLA-B*08:01 (AH8.1)",
    variant: "HLA-B*08 allele",
    or: "4.3 (3.0-6.0)",
    orNum: 4.3,
    source: "Hov 2014, PLOS One (figure not re-verified)",
    mechanism: "Class I peptide presentation to CD8 T cells; ancestral 8.1 haplotype shared with many autoimmune diseases",
    tissue: "Antigen-presenting cells, T cells",
    cls: "HLA",
    tract: "Low. Haplotype-wide LD, essential immune gene, no safe knockout target",
  },
  {
    gene: "HLA-DRB1*13:01-DQB1*06:03",
    variant: "class II haplotype",
    or: "4.9 (3.1-7.9)",
    orNum: 4.9,
    source: "Hov 2014, PLOS One (figure not re-verified)",
    mechanism: "Strongest class II risk haplotype; CD4 T cell peptide presentation. Causal peptide unknown",
    tissue: "Antigen-presenting cells",
    cls: "HLA",
    tract: "Low. Antigen unknown, so no defined edit",
  },
  {
    gene: "NOTCH4 region (class III)",
    variant: "rs116212904",
    or: "2.32 (1.80-3.00)",
    orNum: 2.32,
    source: "Hov 2014, PLOS One (figure not re-verified)",
    mechanism: "Independent MHC class III signal after conditioning on HLA-B*08 and DRB1*13:01",
    tissue: "Uncertain",
    cls: "HLA",
    tract: "Low. Causal gene not demarcated",
  },
  {
    gene: "FOXP1",
    variant: "rs80060485",
    or: "1.44 (1.32-1.58)",
    orNum: 1.44,
    source: "Ji 2017, Nat Genet",
    mechanism: "Transcription factor in B and T cell development; first immune-disease association at this locus",
    tissue: "Lymphocytes",
    cls: "T/B cell",
    tract: "Medium. CRISPRi/a dosage work in primary T cells is feasible",
  },
  {
    gene: "MST1 (3p21)",
    variant: "rs3197999",
    or: "1.33 (1.26-1.40)",
    orNum: 1.33,
    source: "Liu 2013, Nat Genet",
    mechanism: "MSP/RON ligand; missense lead variant, eQTL. Epithelial repair and macrophage signalling",
    tissue: "Hepatocytes (MST1 is liver-secreted), macrophages",
    cls: "Epithelial / innate",
    tract: "High for study. Liver-expressed, so LNP or AAV base editing of the missense allele is testable in mice",
  },
  {
    gene: "CD28 (2q33)",
    variant: "rs7426056",
    or: "1.30 (1.23-1.37)",
    orNum: 1.3,
    source: "Liu 2013, Nat Genet",
    mechanism: "T cell costimulation; regulatory variant near CD28/CTLA4/ICOS",
    tissue: "T cells",
    cls: "T/B cell",
    tract: "High ex vivo. CD28 is routinely edited in T cells",
  },
  {
    gene: "IL2 / IL21 (4q27)",
    variant: "rs13140464",
    or: "1.30 (1.21-1.40)",
    orNum: 1.3,
    source: "Liu 2013, Nat Genet",
    mechanism: "IL-2 signalling sets the Treg/Teff balance; replicated independently in a UK cohort",
    tissue: "T cells",
    cls: "T/B cell",
    tract: "High ex vivo. CRISPRa of IL2RA or IL2 locus edits in Tregs",
  },
  {
    gene: "BCL2L11 (2q13)",
    variant: "rs6720394",
    or: "1.29 (1.10-1.51)",
    orNum: 1.29,
    source: "Melum 2011, Nat Genet",
    mechanism: "BIM, apoptosis of autoreactive lymphocytes; dosage-sensitive",
    tissue: "Lymphocytes",
    cls: "T/B cell",
    tract: "Medium. Dosage is the phenotype, so CRISPRi/a fits better than knockout",
  },
  {
    gene: "PSMG1 (21q22)",
    variant: "rs2836883",
    or: "1.28 (1.21-1.36)",
    orNum: 1.28,
    source: "Liu 2013, Nat Genet",
    mechanism: "Intergenic signal; proteasome assembly chaperone is the nearest gene, causal gene unresolved",
    tissue: "Uncertain",
    cls: "Other",
    tract: "Low until the causal gene is nailed down; an enhancer deletion screen is the first step",
  },
  {
    gene: "PRKD2 / STRN4 (19q13)",
    variant: "rs60652743",
    or: "1.25 (1.16-1.34)",
    orNum: 1.25,
    source: "Liu 2013, Nat Genet",
    mechanism: "Protein kinase D2 in lymphocyte activation; region carries open chromatin and eQTL marks",
    tissue: "Lymphocytes",
    cls: "T/B cell",
    tract: "Medium. Small-molecule-tractable kinase, so editing is mainly a validation tool",
  },
  {
    gene: "IL2RA (10p15)",
    variant: "rs4147359",
    or: "1.24 (1.18-1.30)",
    orNum: 1.24,
    source: "Liu 2013, Nat Genet",
    mechanism: "CD25, high-affinity IL-2 receptor; Treg fitness",
    tissue: "Tregs, activated T cells",
    cls: "T/B cell",
    tract: "High ex vivo. CRISPRa and knock-in at IL2RA are established in primary T cells",
  },
  {
    gene: "BACH2 (6q15)",
    variant: "rs56258221",
    or: "1.23 (1.16-1.31)",
    orNum: 1.23,
    source: "Liu 2013, Nat Genet",
    mechanism: "Transcriptional repressor controlling Treg differentiation and T cell exhaustion",
    tissue: "T cells",
    cls: "T/B cell",
    tract: "High ex vivo. Enhancer tiling with CRISPRi is a clean first experiment",
  },
  {
    gene: "UBASH3A (21q22)",
    variant: "rs1893592",
    or: "1.22 (1.15-1.29)",
    orNum: 1.22,
    source: "Ji 2017, Nat Genet",
    mechanism: "Splice-donor variant three bases past exon 10; protective C allele lowers UBASH3A, a negative regulator of TCR signalling",
    tissue: "T cells, B cells",
    cls: "T/B cell",
    tract: "Highest of the non-HLA set. A single A-to-G or G-to-A base edit reproduces the protective allele",
  },
  {
    gene: "MMEL1 / TNFRSF14 (1p36)",
    variant: "rs3748816",
    or: "1.21 (1.14-1.27)",
    orNum: 1.21,
    source: "Liu 2013, Nat Genet",
    mechanism: "eQTL across two candidate genes; TNFRSF14 is an immune checkpoint receptor",
    tissue: "Lymphocytes",
    cls: "T/B cell",
    tract: "Medium. Two candidate genes, so allele-specific CRISPRi first",
  },
  {
    gene: "CCDC88B (11q23)",
    variant: "rs663743",
    or: "1.20 (1.14-1.26)",
    orNum: 1.2,
    source: "Ji 2017, Nat Genet",
    mechanism: "Required for T cell and dendritic cell effector function in mouse inflammation models",
    tissue: "T cells, dendritic cells",
    cls: "T/B cell",
    tract: "Medium-high ex vivo knockout",
  },
  {
    gene: "CLEC16A (16p13)",
    variant: "rs725613",
    or: "1.20 (1.14-1.26)",
    orNum: 1.2,
    source: "Ji 2017, Nat Genet",
    mechanism: "Autophagy and mitophagy regulator; shared with type 1 diabetes and multiple sclerosis",
    tissue: "Lymphocytes, thymic epithelium",
    cls: "Other",
    tract: "Medium. Dosage effects reported, so CRISPRi titration",
  },
  {
    gene: "SH2B3 / ATXN2 (12q24)",
    variant: "rs3184504",
    or: "1.18 (1.12-1.24)",
    orNum: 1.18,
    source: "Liu 2013, Nat Genet",
    mechanism: "LNK, negative regulator of JAK-STAT; classic pleiotropic autoimmune missense variant",
    tissue: "Haematopoietic cells",
    cls: "Other",
    tract: "High for modelling. Missense variant is a clean base-editing target in cell lines",
  },
  {
    gene: "SIK2 (11q23)",
    variant: "rs7937682",
    or: "1.17 (1.11-1.24)",
    orNum: 1.17,
    source: "Liu 2013, Nat Genet",
    mechanism: "Salt-inducible kinase 2; regulates CRTC/CREB and macrophage polarisation",
    tissue: "Myeloid cells, metabolic tissue",
    cls: "Epithelial / innate",
    tract: "Medium. Causal gene within a wide LD block is unproven",
  },
  {
    gene: "HDAC7 (12q13)",
    variant: "rs11168249",
    or: "1.15 (1.10-1.21)",
    orNum: 1.15,
    source: "Liu 2013, Nat Genet",
    mechanism: "Class IIa HDAC controlling thymic negative selection",
    tissue: "Thymocytes, T cells",
    cls: "T/B cell",
    tract: "Medium. Epigenome editing of the locus is the natural probe",
  },
  {
    gene: "CD226 (18q22)",
    variant: "rs1788097",
    or: "1.15 (1.10-1.21)",
    orNum: 1.15,
    source: "Liu 2013, Nat Genet",
    mechanism: "DNAM-1 activating receptor on T and NK cells; competes with TIGIT",
    tissue: "T cells, NK cells",
    cls: "T/B cell",
    tract: "High ex vivo knockout",
  },
  {
    gene: "GPBAR1 / TGR5 (2q35)",
    variant: "rs11554825",
    or: "1.14 (1.03-1.26), p=0.010",
    orNum: 1.14,
    source: "Hov 2010, PLOS One (verified)",
    mechanism: "Membrane bile acid receptor, but the signal sits in a ~65 kb LD block (chr2:218,250,385-218,314,933, GRCh38) spanning ARPC2, GPBAR1, AAMP, TMBIM1 and PNKD, so the causal gene is unresolved",
    tissue: "Cholangiocytes, macrophages",
    cls: "Bile acid",
    tract: "Mechanistically the most attractive, delivery-wise the hardest, and the causal gene is unproven. Restoring or raising cholangiocyte TGR5 needs biliary delivery",
  },
  {
    gene: "FUT2 (19q13)",
    variant: "rs601338 / rs602662",
    or: "suggestive only: 1.15 / 1.14, p about 2e-6",
    orNum: 0,
    source: "Folseraas 2012, J Hepatol (verified)",
    mechanism: "Secretor status; rs601338 W143X truncates FUT2 and strips alpha-1,2-fucosylated glycans from bile duct epithelium, shifting biliary microbial composition. No genome-wide significant PSC odds ratio has been published",
    tissue: "Biliary and gut epithelium",
    cls: "Epithelial / innate",
    tract: "Medium. The nonsense SNP is a textbook base-editing correction target, and the microbiome phenotype is the better-established readout; the risk association itself is suggestive only",
  },
  {
    gene: "NKX2-3 (10q24)",
    variant: "rs7911680",
    or: "0.94 MTAG (p=1.33e-8); 0.88 PSC-only (p=1.28e-5)",
    orNum: 0.94,
    source: "Nat Commun 2023 MTAG, Table 2 (verified)",
    mechanism: "Gut lymphoid tissue and vascular addressin patterning; candidate for the gut-liver lymphocyte homing axis. Significance comes from multi-trait analysis with IBD, so the signal is IBD-driven",
    tissue: "Gut stroma, endothelium",
    cls: "Gut-liver axis",
    tract: "Low-medium. MTAG and cross-disease derived, not an independent genome-wide PSC association; replication p=1.2e-3 only",
  },
  {
    gene: "CARD9 (9q34)",
    variant: "rs4077515 (T allele)",
    orNum: 1.21,
    or: "1.21 (1.07-1.37), P=2.18e-3",
    source: "Janse 2011, Hepatology (verified)",
    mechanism: "Innate sensing of fungal and bacterial ligands. rs4077515 is a strong cis-eQTL for CARD9 (p=5.81e-125), but the ~120 kb 9q34 block also carries GPSM1, SNAPC4, SDCCAG3, PMPCA, INPP5E and KIAA0310",
    tissue: "Myeloid cells, gut epithelium",
    cls: "Gut-liver axis",
    tract: "Medium ex vivo in myeloid cells. Not genome-wide significant (joint P=8.41e-4), so treat as a candidate rather than an established locus",
  },
];

const CLASSES = ["All", "HLA", "T/B cell", "Bile acid", "Epithelial / innate", "Gut-liver axis", "Other"];

type Pam = "NGG" | "NG" | "NNGRRT" | "TTTV" | "NRN";

const PAM_INFO: Record<Pam, { label: string; enzyme: string; len: number; spacer: number; side: "down" | "up" }> = {
  NGG: { label: "SpCas9 NGG", enzyme: "SpCas9", len: 3, spacer: 20, side: "down" },
  NG: { label: "SpCas9-NG", enzyme: "SpCas9-NG", len: 2, spacer: 20, side: "down" },
  NNGRRT: { label: "SaCas9 NNGRRT", enzyme: "SaCas9", len: 6, spacer: 21, side: "down" },
  TTTV: { label: "Cas12a TTTV", enzyme: "AsCas12a / LbCas12a", len: 4, spacer: 23, side: "up" },
  // SpRY near-PAMless SpCas9 variant; relaxed NRN (>NYN) PAM. Walton et al., Science 2020 (PMID 32217751).
  NRN: { label: "SpRY NRN (near-PAMless)", enzyme: "SpRY", len: 3, spacer: 20, side: "down" },
};

const IUPAC: Record<string, string> = {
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
  M: "AC",
};

function matchPam(seq: string, start: number, pam: string): boolean {
  if (start < 0 || start + pam.length > seq.length) return false;
  for (let i = 0; i < pam.length; i++) {
    const allowed = IUPAC[pam[i]];
    if (!allowed || allowed.indexOf(seq[start + i]) === -1) return false;
  }
  return true;
}

function revComp(seq: string): string {
  const map: Record<string, string> = { A: "T", T: "A", G: "C", C: "G", N: "N" };
  let out = "";
  for (let i = seq.length - 1; i >= 0; i--) out += map[seq[i]] || "N";
  return out;
}

function gcOf(seq: string): number {
  if (!seq.length) return 0;
  let n = 0;
  for (const c of seq) if (c === "G" || c === "C") n++;
  return (n / seq.length) * 100;
}

function heuristic(spacer: string): number {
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

type Hit = {
  spacer: string;
  pam: string;
  pos: number;
  strand: string;
  gc: number;
  score: number;
};

function findGuides(raw: string, pam: Pam): Hit[] {
  const seq = raw.toUpperCase().replace(/[^ACGTN]/g, "");
  if (seq.length < 25) return [];
  const info = PAM_INFO[pam];
  const hits: Hit[] = [];
  const scan = (strandSeq: string, strand: string) => {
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
        score: heuristic(spacer),
      });
    }
  };
  scan(seq, "+");
  scan(revComp(seq), "-");
  return hits.sort((a, b) => b.score - a.score);
}

const DEMO =
  "GTCCCAGGCTGAGGCAGTGACCTTGCTGAACGTGGACAGCCTGGATAACCGGCTGCAGGTGACCAAGGAGTTTGGCCACAGCCTGAGCAACTGCATCGGAGTGCTGAAGTCCCGGTAGCTGAAGGACATCCTGAGCAGAGTGCAGGAGTACCTGAGGCCTGAGGACCTGAGCAAGTGCCTGGTGAGCAAGTTTGAGGGCAAC";

export { findGuides, revComp, gcOf, heuristic, matchPam };
