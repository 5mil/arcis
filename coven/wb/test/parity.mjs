import * as esbuild from "esbuild";
import { pathToFileURL } from "url";
import fs from "fs";
async function load(n){ const o=`test/b-${n}.mjs`; await esbuild.build({entryPoints:[`test/lib-${n}.ts`],outfile:o,bundle:true,format:"esm",platform:"node",logLevel:"error"}); return import(pathToFileURL(o).href+`?t=${Date.now()}`);}
const psc=await load("psc"), vv=await load("vv");
let pass=0,fail=0; const F=[];
const chk=(name,cond)=>{ if(cond){pass++;} else {fail++;F.push(name);} console.log((cond?"PASS":"FAIL")+"  "+name); };
// Independent reference implementations of the documented algorithms (not copied from the port).
const RCMAP={A:"T",T:"A",G:"C",C:"G",N:"N"};
function refRC(s){let o="";for(let i=s.length-1;i>=0;i--)o+=RCMAP[s[i]]||"N";return o;}
const IUP={A:"A",C:"C",G:"G",T:"T",N:"ACGT",R:"AG",Y:"CT",V:"ACG",W:"AT",S:"CG",K:"GT",M:"AC"};
function pamOk(seq,st,pam){if(st<0||st+pam.length>seq.length)return false;for(let i=0;i<pam.length;i++){const a=IUP[pam[i]];if(!a||a.indexOf(seq[st+i])<0)return false;}return true;}
// PSC reference finder (mirrors the spec in the page)
const PSC_PAM={NGG:{len:3,spacer:20,side:"down"},NG:{len:2,spacer:20,side:"down"},NNGRRT:{len:6,spacer:21,side:"down"},TTTV:{len:4,spacer:23,side:"up"},NRN:{len:3,spacer:20,side:"down"}};
function gcOf(s){if(!s.length)return 0;let n=0;for(const c of s)if(c==="G"||c==="C")n++;return n/s.length*100;}
function pscHeur(sp){const gc=gcOf(sp);let s=100;s-=Math.abs(gc-50)*1.2;if(sp.indexOf("TTTT")>=0)s-=30;if(/(A{5,}|C{5,}|G{5,}|T{5,})/.test(sp))s-=15;if(sp[sp.length-1]==="G")s+=5;if(gc>80||gc<20)s-=20;const seed=gcOf(sp.slice(-8));if(seed>75)s-=8;return Math.max(0,Math.min(100,Math.round(s)));}
function pscRef(raw,pam){const seq=raw.toUpperCase().replace(/[^ACGTN]/g,"");if(seq.length<25)return[];const info=PSC_PAM[pam];const hits=[];const scan=(ss,strand)=>{for(let i=0;i<ss.length;i++){if(!pamOk(ss,i,pam))continue;let sp="",pos=0;if(info.side==="down"){if(i-info.spacer<0)continue;sp=ss.slice(i-info.spacer,i);pos=i-info.spacer;}else{if(i+info.len+info.spacer>ss.length)continue;sp=ss.slice(i+info.len,i+info.len+info.spacer);pos=i+info.len;}if(sp.indexOf("N")>=0)continue;const dp=strand==="+"?pos+1:ss.length-pos-sp.length+1;hits.push({spacer:sp,pam:ss.slice(i,i+info.len),pos:dp,strand,gc:Math.round(gcOf(sp)),score:pscHeur(sp)});}};scan(seq,"+");scan(refRC(seq),"-");return hits.sort((a,b)=>b.score-a.score);}
// VV reference finder
const VV_PAM={ngg:{re:/^[ACGT]GG$/,len:20,pl:3,tp:true},ng:{re:/^[ACGT]G$/,len:20,pl:2,tp:true},nngrrt:{re:/^[ACGT][ACGT]G[AG][AG]T$/,len:21,pl:6,tp:true},tttv:{re:/^TTT[ACG]$/,len:23,pl:4,tp:false},nrn:{re:/^[ACGT][AG][ACGT]$/,len:20,pl:3,tp:true}};
function vvHeur(sp){const g=gcOf(sp);let s=100-Math.abs(g-50)*1.4;if(/TTTT/.test(sp))s-=25;if(/(A{5}|C{5}|G{5}|T{5})/.test(sp))s-=15;const l=sp.slice(-1);if(l==="G"||l==="C")s+=5;return Math.max(0,Math.min(100,Math.round(s)));}
function vvRef(seq,key){const cfg=VV_PAM[key];const out=[];const scan=(s,strand)=>{for(let i=0;i+cfg.pl<=s.length;i++){const pam=s.slice(i,i+cfg.pl);if(!cfg.re.test(pam))continue;let sp="",st=0;if(cfg.tp){if(i<cfg.len)continue;sp=s.slice(i-cfg.len,i);st=i-cfg.len;}else{if(i+cfg.pl+cfg.len>s.length)continue;sp=s.slice(i+cfg.pl,i+cfg.pl+cfg.len);st=i+cfg.pl;}if(/[^ACGT]/.test(sp))continue;const pos=strand==="+"?st+1:s.length-st-sp.length+1;out.push({spacer:sp,pam,pos,strand,gc:Math.round(gcOf(sp)),score:vvHeur(sp)});}};scan(seq,"+");scan(refRC(seq),"-");return out.sort((a,b)=>b.score-a.score).slice(0,40);}

function rnd(n,seed){let x=seed;const o=[];const A="ACGT";for(let i=0;i<n;i++){x=(x*1103515245+12345)&0x7fffffff;o.push(A[x%4]);}return o.join("");}
const cases=[
 "GTCCCAGGCTGAGGCAGTGACCTTGCTGAACGTGGACAGCCTGGATAACCGGCTGCAGGTGACCAAGGAGTTTGGCCACAGCCTGAGCAACTGCATCGGAGTGCTGAAGTCCCGG",
 "GCTAGCTGACCTGGAGTTCAGGCTGGTCACGTGACCTAGGACCTTGAGCTCAGGTTCCAGACCAGCCTGGGCAACATAGCGAGACCCCGTCTCTACAAAA",
 "AGG".repeat(12),            // PAM at very ends, dense
 "TTTA"+rnd(60,7)+"TTTC",     // Cas12a PAMs near ends
 "GGGGGGGGGGGGGGGGGGGGGGGGGGGGGG", // homopolymer
 rnd(200,13), rnd(200,99), rnd(35,3), "ACGT".repeat(10),
 "N"+rnd(50,5)+"NGG"+rnd(25,8), // Ns
 rnd(300,21).slice(0,25),    // minimum length edge
 "cccaggctgNNNtttt"+rnd(40,2),
];
const norm=(h)=>h.map(x=>[x.spacer,x.pam,x.pos,x.strand,x.gc,x.score].join("|")).join(",");
let totalGuides=0;
for(const pamK of ["NGG","NG","NNGRRT","TTTV","NRN"]){
 for(const [i,seq] of cases.entries()){
  const got=psc.findGuides(seq,pamK); const ref=pscRef(seq,pamK);
  totalGuides+=got.length;
  chk(`PSC ${pamK} case${i} (n=${got.length})`, norm(got)===norm(ref));
 }
}
for(const pamK of ["ngg","ng","nngrrt","tttv","nrn"]){
 for(const [i,seq] of cases.entries()){
  const clean=seq.toUpperCase().replace(/[^ACGTN]/g,"");
  const got=vv.findGuides(clean,pamK); const ref=vvRef(clean,pamK);
  totalGuides+=got.length;
  chk(`VV ${pamK} case${i} (n=${got.length})`, norm(got)===norm(ref));
 }
}
// revComp spot checks incl. reverse strand + edge PAM
chk("PSC revComp", psc.revComp("ACGTN")==="NACGT");
chk("VV rc", vv.rc("AACGG")==="CCGTT");
{let minus=0,plus=0,ends=0;for(const s of cases){for(const p of ["NGG","NG","NNGRRT","TTTV","NRN"]){for(const h of psc.findGuides(s,p)){if(h.strand==="-")minus++;else plus++;if(h.pos===1)ends++;}}}chk(`PSC guides cover +strand (${plus}), -strand (${minus}), pos-1/PAM-at-end (${ends})`, minus>0&&plus>0&&ends>0);}
// SpRY near-PAMless (NRN) — paper-grounded test (Walton et al., Science 2020, PMID 32217751):
// SpRY edits at relaxed NRN PAMs that classic SpCas9 (NGG) cannot. Build a 20 nt spacer followed by an NAN PAM "GAT".
{
  const spacer20 = "ACGTACGTACGTACGTACGT"; // 20 nt
  const site = spacer20 + "GAT" + "CCCCCCCC"; // GAT at pos 21-23 = N(G)R(A)N(T) -> NRN not NGG; pad so len>=25 (PSC finder minimum)
  const sp = psc.findGuides(site, "NRN");
  const found = sp.find(h => h.strand === "+" && h.pos === 1 && h.spacer === spacer20 && h.pam === "GAT");
  chk("SpRY NRN finds the NAN-PAM site SpCas9 cannot (PSC finder)", !!found);
  chk("SpCas9 NGG does NOT find that NAN-PAM site (PSC finder)", !psc.findGuides(site, "NGG").some(h => h.pos === 1 && h.strand === "+"));
  const vvg = vv.findGuides(site, "nrn");
  chk("SpRY NRN finds the NAN-PAM site (VV finder)", vvg.some(h => h.strand === "+" && h.pos === 1 && h.spacer === spacer20 && h.pam === "GAT"));
  chk("SpCas9 ngg does NOT find that NAN-PAM site (VV finder)", !vv.findGuides(site, "ngg").some(h => h.pos === 1 && h.strand === "+"));
  // NRN must reject a pyrimidine-center PAM like "CTA" at that position (T is not R)
  const site2 = spacer20 + "CTA" + "CCCCCCCC";
  chk("SpRY NRN rejects NYN center (CTA) at pos 1 (PSC finder)", !psc.findGuides(site2, "NRN").some(h => h.pos === 1 && h.strand === "+" && h.pam === "CTA"));
}

console.log(`\n== parity: ${pass}/${pass+fail} passed; ${totalGuides} total guides compared`);
if(fail){console.log("FAILURES:",F.join("; "));process.exit(1);}
