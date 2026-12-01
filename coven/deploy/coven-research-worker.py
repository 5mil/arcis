#!/usr/bin/env python3
"""Coven research worker (literature + local LLM only; NO genomics compute).

Runs as a small daemon under its own systemd unit on the new VPS. It is the ONLY
coven component with outbound internet: it searches PubMed (E-utilities) and
Europe PMC, fetches abstracts and open-access full text, embeds + reranks with the
local models (127.0.0.1), and synthesizes an answer with inline PMID citations
using local gpt-oss-20b (127.0.0.1:8081). The console only drops job files and
reads status/result files, so the console process itself stays loopback-only.

Config (optional): /etc/arcis/secrets/research.env with NCBI_EMAIL=... and/or
NCBI_API_KEY=... . If absent, no contact email/tool params are sent (polite rate
limit only). Results are stored under /opt/coven/data/research/<workbench>/.
"""
import json, os, re, sys, time, urllib.parse, urllib.request, html, glob, traceback, hashlib

ROOT = os.environ.get("COVEN_ROOT", "/opt/coven")
BASE = os.path.join(ROOT, "data", "research")
QUEUE = os.path.join(BASE, "queue")
EMBED_PORT = int(os.environ.get("COVEN_EMBED_PORT", "8110"))
RERANK_PORT = int(os.environ.get("COVEN_RERANK_PORT", "8113"))
LLM_PORT = int(os.environ.get("COVEN_LLM_PORT", "8081"))
UA = "coven-research/1.0 (fizz.beer; research use)"
NCBI_EMAIL = NCBI_API_KEY = None

def load_cfg():
    global NCBI_EMAIL, NCBI_API_KEY
    p = os.path.join(ROOT, "secrets", "research.env")
    if os.path.exists(p):
        for line in open(p):
            line = line.strip()
            if line.startswith("NCBI_EMAIL="): NCBI_EMAIL = line.split("=", 1)[1].strip() or None
            if line.startswith("NCBI_API_KEY="): NCBI_API_KEY = line.split("=", 1)[1].strip() or None

def http_get(url, tries=3, timeout=30):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            last = e; time.sleep(1.5 * (i + 1))
    raise last

def http_post(port, path, payload, timeout=600):
    data = json.dumps(payload).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data,
                                 headers={"Content-Type": "application/json", "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())

# ------------------------------------------------------------------ Model catalog + router/scheduler
import subprocess
CATALOG_PATH = "/opt/llama/models/catalog.json"
BIG_RSS_GB = 10.0  # models at/above this peak RSS are "big": only one big model resident at a time
MEM_HEADROOM_GB = 3.5  # measured: verifier swap with planner resident bottomed at 2.7 GB free

# Default model per engine role (overridable per job via job["models"][role]).
ROLE_DEFAULTS = {
    "planner": "qwen3-4b-instruct",      # small, fast, resident beside gpt-oss
    "screener": "qwen3-4b-instruct",
    "synthesizer": "gpt-oss-20b",        # deep reader / writer (big)
    "verifier": "qwen3-30b-a3b-instruct", # different family from gpt-oss, non-thinking MoE, swapped in on demand (big)
    "embed": "qwen3-embedding-0.6b",
    "rerank": "qwen3-reranker-0.6b",
}

_CATALOG = None
def catalog():
    global _CATALOG
    if _CATALOG is None:
        try:
            c = json.load(open(CATALOG_PATH))
            ms = c if isinstance(c, list) else c.get("models", [])
            _CATALOG = {m["instance"]: m for m in ms}
        except Exception:
            _CATALOG = {}
    return _CATALOG

def model_info(instance):
    return catalog().get(instance, {})

def is_big(instance):
    return float(model_info(instance).get("peak_rss_gb") or 0) >= BIG_RSS_GB

def resolve(role, overrides):
    inst = (overrides or {}).get(role) or ROLE_DEFAULTS.get(role)
    if inst not in catalog():
        inst = ROLE_DEFAULTS.get(role)
    return inst

def mem_available_gb():
    try:
        for line in open("/proc/meminfo"):
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) / (1024 * 1024)
    except Exception:
        pass
    return 0.0

def unit_active(instance):
    try:
        r = subprocess.run(["/usr/bin/systemctl", "is-active", f"llama@{instance}"],
                           capture_output=True, text=True, timeout=10)
        return r.stdout.strip() == "active"
    except Exception:
        return False

def health_wait(port, timeout=120):
    t = time.time()
    while time.time() - t < timeout:
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{port}/health", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=5) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(2)
    return False

def active_big_models():
    out = []
    for inst, m in catalog().items():
        if is_big(inst) and unit_active(inst):
            out.append(inst)
    return out

MODELS_STATE = "/opt/coven/data/models-state.json"   # written by coven-bot (focus mode)
MODELS_LOCK = "/opt/coven/data/models.lock"          # one model start at a time, shared with coven-bot

def focus_model():
    try: return (json.load(open(MODELS_STATE)).get("focus") or {}).get("model")
    except Exception: return None

def sysctl(action, instance):
    if action == "start":
        fm = focus_model()
        if fm and fm != instance:
            return False, f"focus mode is active (only {fm} may run); research is unavailable until the admin turns it off"
        import fcntl
        with open(MODELS_LOCK, "a+") as lf:
            fcntl.flock(lf, fcntl.LOCK_EX)
            r = subprocess.run(["/usr/bin/sudo", "-n", "/usr/bin/systemctl", action, f"llama@{instance}"],
                               capture_output=True, text=True, timeout=120)
    else:
        r = subprocess.run(["/usr/bin/sudo", "-n", "/usr/bin/systemctl", action, f"llama@{instance}"],
                           capture_output=True, text=True, timeout=120)
    return r.returncode == 0, (r.stderr or r.stdout).strip()

FREED_SMALL = set()   # small LLMs stopped to make room for a big swap-in; restored afterwards if resident
RESIDENT_SMALL = ("qwen3-4b-instruct",)   # planner/screener default stays resident beside gpt-oss

def restore_residents(synth, log):
    """After a verifier swap: bring the default big model back, then re-start resident small models
    that were freed for RAM. Ad-hoc small models (e.g. a picked screener) are left stopped."""
    ensure_model(synth, log)
    for inst in list(FREED_SMALL):
        FREED_SMALL.discard(inst)
        if inst in RESIDENT_SMALL and not unit_active(inst):
            need = float(model_info(inst).get("peak_rss_gb") or 0) + MEM_HEADROOM_GB
            if mem_available_gb() >= need:
                ok, msg = sysctl("start", inst)
                log(f"restored resident small model {inst} ({'ok' if ok else msg})")
            else:
                log(f"left {inst} stopped: only {mem_available_gb():.1f} GB free")

def ensure_model(instance, log):
    """Ensure a model is up, honoring the one-big-model rule and RAM headroom.
    Returns (port, swapped_out_list). Raises on failure."""
    info = model_info(instance)
    port = info.get("port")
    if not port:
        raise RuntimeError(f"unknown model instance: {instance}")
    if unit_active(instance) and health_wait(port, 20):
        return port, []
    swapped = []
    need = float(info.get("peak_rss_gb") or 0) + MEM_HEADROOM_GB
    if is_big(instance):
        # 1) stop other big models (one-big-model rule)
        for other in active_big_models():
            if other != instance:
                ok, msg = sysctl("stop", other)
                log(f"swap: stopped big model {other} ({'ok' if ok else msg})")
                swapped.append(other)
        for _ in range(15):
            if mem_available_gb() >= need:
                break
            time.sleep(2)
        # 2) if still short, free non-essential small LLMs (keep embeddings + reranker), largest first
        if mem_available_gb() < need:
            smalls = sorted([(float(model_info(i).get("peak_rss_gb") or 0), i) for i in catalog()
                             if model_info(i).get("kind") == "llm" and not is_big(i) and i != instance and unit_active(i)],
                            reverse=True)
            for _, other in smalls:
                if mem_available_gb() >= need:
                    break
                ok, msg = sysctl("stop", other)
                log(f"freed small model {other} for RAM ({'ok' if ok else msg})")
                swapped.append(other)
                if ok: FREED_SMALL.add(other)
                for _ in range(8):
                    if mem_available_gb() >= need:
                        break
                    time.sleep(2)
    avail = mem_available_gb()
    if avail < need:
        raise RuntimeError(f"not enough RAM for {instance}: need ~{need:.1f} GB, have {avail:.1f} GB")
    ok, msg = sysctl("start", instance)
    if not ok:
        raise RuntimeError(f"failed to start {instance}: {msg}")
    log(f"started {instance} (big={is_big(instance)})")
    if not health_wait(port, info.get("load_s", 30) * 4 + 60):
        raise RuntimeError(f"{instance} did not become healthy")
    return port, swapped

THINK_RE = re.compile(r"<think>.*?</think>", re.S)

def _clean(txt):
    """Drop inline <think> blocks (GLM/Qwen3.5/R1 templates) and stray zero-width chars."""
    txt = THINK_RE.sub("", txt or "")
    if "</think>" in txt:                     # unterminated opening tag stripped by the server
        txt = txt.split("</think>", 1)[1]
    return txt.replace("\u200b", "").strip()

def chat(instance, system_p, user_p, log, max_tokens=900, temperature=0.2, timeout=1800,
         reasoning_effort=None, continuations=2):
    """OpenAI-compatible chat on a local llama-server, robust to:
    - hidden reasoning eating the budget (empty content) -> retry with low effort + 1.8x budget,
      then fall back to the reasoning text;
    - finish_reason=length (answer cut mid-sentence) -> up to `continuations` follow-up turns that
      continue exactly where the text stopped."""
    port, _ = ensure_model(instance, log)
    t = time.time()
    msgs = [{"role": "system", "content": system_p}, {"role": "user", "content": user_p}]
    payload = {"messages": msgs, "max_tokens": max_tokens, "temperature": temperature}
    if instance != "gpt-oss-20b":
        # thinking models (GLM-4.7-Flash, Qwen3.5, R1) otherwise spend the whole budget on hidden reasoning
        payload["chat_template_kwargs"] = {"enable_thinking": False}
    elif reasoning_effort:
        payload["chat_template_kwargs"] = {"reasoning_effort": reasoning_effort}
    gen_tokens = 0
    def call(pl):
        nonlocal gen_tokens
        d = http_post(port, "/v1/chat/completions", pl, timeout=timeout)
        ch = d["choices"][0]; m = ch.get("message") or {}
        gen_tokens += int((d.get("usage") or {}).get("completion_tokens") or 0)
        content = _clean(m.get("content"))
        reasoning = (m.get("reasoning_content") or "").strip()
        log(f"{instance}: finish={ch.get('finish_reason')} content={len(content)}ch reasoning={len(reasoning)}ch")
        return d, ch.get("finish_reason"), content, reasoning
    d, fin, content, reasoning = call(payload)
    if not content:
        log(f"{instance}: empty content, retrying with low reasoning effort and a bigger budget")
        payload["max_tokens"] = int(max_tokens * 1.8)
        payload.setdefault("chat_template_kwargs", {})["reasoning_effort"] = "low"
        d, fin, content, reasoning = call(payload)
    if not content and reasoning:
        log(f"{instance}: empty content, using its reasoning text")
        content = "(from the model's reasoning trace)\n" + reasoning[-4000:]
        fin = "stop"
    n = 0
    while content and fin == "length" and n < continuations:
        n += 1
        log(f"{instance}: hit max_tokens, continuation {n}/{continuations}")
        cont = dict(payload)
        cont["messages"] = msgs + [{"role": "assistant", "content": content},
                                   {"role": "user", "content": "Continue exactly where you stopped, mid-sentence if needed. "
                                    "Do not repeat earlier text, do not restart, keep the same citation style; finish the answer."}]
        cont["max_tokens"] = max(400, max_tokens // 2)
        d, fin, more, _ = call(cont)
        if not more:
            break
        sep = "" if content.endswith((" ", "\n")) or more.startswith((" ", "\n", ".", ",", ";", ")")) else " "
        content = content + sep + more
    if fin == "length":
        content = content.rstrip() + "\n\n_(truncated at the token budget)_"
    dt = round(time.time() - t, 1)
    tps = (d.get("timings", {}) or {}).get("predicted_per_second")
    return content, {"instance": instance, "port": port, "seconds": dt, "gen_tps": tps,
                     "continuations": n, "finish": fin, "completion_tokens": gen_tokens}

def eutils_common():
    q = {}
    if NCBI_EMAIL: q["email"] = NCBI_EMAIL; q["tool"] = "coven-research"
    if NCBI_API_KEY: q["api_key"] = NCBI_API_KEY
    return q

RATE = 0.34 if not NCBI_API_KEY else 0.11

def esearch(term, retmax):
    q = {"db": "pubmed", "term": term, "retmax": str(retmax), "retmode": "json", "sort": "relevance"}
    q.update(eutils_common())
    d = json.loads(http_get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?" + urllib.parse.urlencode(q)))
    time.sleep(RATE)
    return d.get("esearchresult", {}).get("idlist", [])

def esummary(pmids):
    if not pmids: return {}
    q = {"db": "pubmed", "id": ",".join(pmids), "retmode": "json"}
    q.update(eutils_common())
    d = json.loads(http_get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?" + urllib.parse.urlencode(q)))
    time.sleep(RATE)
    return d.get("result", {})

def efetch_abstracts(pmids):
    if not pmids: return {}
    q = {"db": "pubmed", "id": ",".join(pmids), "rettype": "abstract", "retmode": "xml"}
    q.update(eutils_common())
    xml = http_get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?" + urllib.parse.urlencode(q))
    time.sleep(RATE)
    out = {}
    for art in re.split(r"<PubmedArticle>", xml)[1:]:
        m = re.search(r"<PMID[^>]*>(\d+)</PMID>", art)
        if not m: continue
        pmid = m.group(1)
        texts = re.findall(r"<AbstractText[^>]*>(.*?)</AbstractText>", art, re.S)
        ab = " ".join(re.sub(r"<[^>]+>", "", t) for t in texts)
        out[pmid] = html.unescape(ab).strip()
    return out

def europepmc_search(term, pageSize):
    q = {"query": term, "format": "json", "pageSize": str(pageSize), "resultType": "core", "sort": "CITED desc"}
    d = json.loads(http_get("https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urllib.parse.urlencode(q)))
    time.sleep(0.2)
    res = []
    for r in d.get("resultList", {}).get("result", []):
        res.append({"pmid": r.get("pmid"), "pmcid": r.get("pmcid"), "title": r.get("title"),
                    "abstract": (r.get("abstractText") or ""), "year": r.get("pubYear"),
                    "journal": (r.get("journalInfo", {}) or {}).get("journal", {}).get("title"),
                    "isOA": r.get("isOpenAccess") == "Y", "authors": r.get("authorString"),
                    "cited": r.get("citedByCount")})
    return res

def europepmc_fulltext(pmcid):
    try:
        xml = http_get(f"https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML", timeout=40)
        time.sleep(0.2)
        body = re.search(r"<body>(.*?)</body>", xml, re.S)
        src = body.group(1) if body else xml
        src = re.sub(r"<(table|table-wrap|xref|fig|disp-formula)[^>]*>.*?</\1>", " ", src, flags=re.S)
        txt = html.unescape(re.sub(r"<[^>]+>", " ", src))
        return re.sub(r"\s+", " ", txt).strip()
    except Exception:
        return ""

PREPRINT_SOURCES = ("PPR",)  # Europe PMC source for bioRxiv/medRxiv preprints

def europepmc_search_ex(term, pageSize, extra=""):
    """Europe PMC search returning papers incl. preprints (PPR). extra appends to the query."""
    full = term + (" " + extra if extra else "")
    q = {"query": full, "format": "json", "pageSize": str(pageSize), "resultType": "core", "sort": "P_PDATE_D desc"}
    d = json.loads(http_get("https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urllib.parse.urlencode(q)))
    time.sleep(0.2)
    out = []
    for r in d.get("resultList", {}).get("result", []):
        src = r.get("source")
        out.append({"pmid": r.get("pmid"), "pmcid": r.get("pmcid"), "doi": r.get("doi"),
                    "title": r.get("title"), "abstract": (r.get("abstractText") or ""),
                    "year": r.get("pubYear"), "date": r.get("firstPublicationDate"),
                    "journal": (r.get("journalInfo", {}) or {}).get("journal", {}).get("title") or r.get("bookOrReportDetails"),
                    "isOA": r.get("isOpenAccess") == "Y", "authors": r.get("authorString"),
                    "cited": r.get("citedByCount"), "source": src, "epmc_id": r.get("id"),
                    "is_preprint": src in PREPRINT_SOURCES or (r.get("pubType") or "").find("preprint") >= 0})
    return out

def europepmc_references(source, ext_id, limit=25):
    """One hop: the reference list of a paper (what it cites)."""
    try:
        url = f"https://www.ebi.ac.uk/europepmc/webservices/rest/{source}/{ext_id}/references?format=json&pageSize={limit}"
        d = json.loads(http_get(url, timeout=30)); time.sleep(0.2)
        out = []
        for r in d.get("referenceList", {}).get("reference", []):
            if r.get("id") and r.get("source"):
                out.append({"pmid": r.get("id") if r.get("source") == "MED" else None,
                            "title": r.get("title"), "year": r.get("pubYear"),
                            "journal": r.get("journalAbbreviation"), "doi": r.get("doi"),
                            "source": r.get("source"), "ext_id": r.get("id")})
        return out
    except Exception:
        return []

def _norm_paper(pmid=None, doi=None, title="", abstract="", year=None, journal=None,
                source=None, is_preprint=False, pmcid=None, isOA=False, authors=None, cited=None, url=None):
    doi = (doi or "").lower().replace("https://doi.org/", "").strip() or None
    return {"pmid": pmid, "doi": doi, "pmcid": pmcid, "title": title or "", "abstract": abstract or "",
            "year": str(year) if year else None, "journal": journal, "source": source,
            "is_preprint": bool(is_preprint), "isOA": bool(isOA), "authors": authors, "cited": cited, "url": url}

def paper_key(p):
    if p.get("pmid"): return "pmid:" + str(p["pmid"])
    if p.get("doi"): return "doi:" + p["doi"]
    if p.get("pmcid"): return "pmc:" + p["pmcid"]
    return "ti:" + re.sub(r"\W+", "", (p.get("title") or "").lower())[:60]

# --- wider keyless sources (all best-effort; a failing source is skipped) ---
def openalex_search(term, n=8, mailto=None):
    try:
        q = {"search": term, "per-page": str(n), "sort": "relevance_score:desc"}
        if mailto: q["mailto"] = mailto
        url = "https://api.openalex.org/works?" + urllib.parse.urlencode(q)
        d = json.loads(http_get(url, tries=3, timeout=25)); time.sleep(0.3)
        out = []
        for w in d.get("results", []):
            ids = w.get("ids", {})
            pmid = (ids.get("pmid") or "").rsplit("/", 1)[-1] or None
            inv = w.get("abstract_inverted_index")
            ab = ""
            if inv:
                pos = {}
                for word, idxs in inv.items():
                    for i in idxs: pos[i] = word
                ab = " ".join(pos[i] for i in sorted(pos))
            out.append(_norm_paper(pmid=pmid, doi=w.get("doi"), title=w.get("title") or "", abstract=ab,
                                   year=w.get("publication_year"), source="OpenAlex",
                                   is_preprint=(w.get("type") == "preprint"),
                                   cited=w.get("cited_by_count"), url=w.get("id")))
        return out
    except Exception:
        return []

def openalex_citation_graph(dois, hops=1, per=10, mailto=None):
    """Follow references (what a work cites) up to `hops` using OpenAlex. Returns papers."""
    seen = set(); out = []; frontier = [d for d in dois if d]
    for _ in range(hops):
        nxt = []
        for doi in frontier[:6]:
            try:
                url = f"https://api.openalex.org/works/https://doi.org/{doi}"
                if mailto: url += "?mailto=" + mailto
                w = json.loads(http_get(url, tries=2, timeout=20)); time.sleep(0.3)
            except Exception:
                continue
            for ref in (w.get("referenced_works") or [])[:per]:
                if ref in seen: continue
                seen.add(ref)
                try:
                    rw = json.loads(http_get(ref + ("?mailto=" + mailto if mailto else ""), tries=2, timeout=20)); time.sleep(0.25)
                except Exception:
                    continue
                ids = rw.get("ids", {})
                pmid = (ids.get("pmid") or "").rsplit("/", 1)[-1] or None
                out.append(_norm_paper(pmid=pmid, doi=rw.get("doi"), title=rw.get("title") or "",
                                       year=rw.get("publication_year"), source="OpenAlex-citation",
                                       cited=rw.get("cited_by_count"), url=rw.get("id")))
                if rw.get("doi"): nxt.append(rw["doi"].replace("https://doi.org/", ""))
        frontier = nxt
        if not frontier: break
    return out

def semantic_scholar_search(term, n=8):
    try:
        url = ("https://api.semanticscholar.org/graph/v1/paper/search?"
               + urllib.parse.urlencode({"query": term, "limit": str(n),
                                         "fields": "title,year,abstract,externalIds,venue,citationCount,isOpenAccess"}))
        d = json.loads(http_get(url, tries=4, timeout=25)); time.sleep(1.0)
        out = []
        for w in d.get("data", []) or []:
            ext = w.get("externalIds") or {}
            out.append(_norm_paper(pmid=ext.get("PubMed"), doi=ext.get("DOI"), title=w.get("title") or "",
                                   abstract=w.get("abstract") or "", year=w.get("year"), journal=w.get("venue"),
                                   source="SemanticScholar", isOA=bool(w.get("isOpenAccess")),
                                   cited=w.get("citationCount")))
        return out
    except Exception:
        return []

def crossref_search(term, n=6, mailto=None):
    try:
        q = {"query": term, "rows": str(n), "select": "DOI,title,abstract,issued,container-title,author,is-referenced-by-count"}
        if mailto: q["mailto"] = mailto
        d = json.loads(http_get("https://api.crossref.org/works?" + urllib.parse.urlencode(q), tries=3, timeout=25)); time.sleep(0.3)
        out = []
        for w in d.get("message", {}).get("items", []):
            yr = None
            try: yr = (w.get("issued", {}).get("date-parts") or [[None]])[0][0]
            except Exception: pass
            ab = re.sub(r"<[^>]+>", "", w.get("abstract") or "")
            out.append(_norm_paper(doi=w.get("DOI"), title=" ".join(w.get("title") or []), abstract=ab,
                                   year=yr, journal=" ".join(w.get("container-title") or []),
                                   source="Crossref", cited=w.get("is-referenced-by-count")))
        return out
    except Exception:
        return []

def clinicaltrials_search(term, n=6):
    try:
        url = "https://clinicaltrials.gov/api/v2/studies?" + urllib.parse.urlencode(
            {"query.term": term, "pageSize": str(n)})
        d = json.loads(http_get(url, tries=3, timeout=25)); time.sleep(0.3)
        out = []
        for st in d.get("studies", []):
            ps = st.get("protocolSection", {})
            idm = ps.get("identificationModule", {})
            nct = idm.get("nctId")
            desc = ps.get("descriptionModule", {})
            status = ps.get("statusModule", {}).get("overallStatus")
            out.append({"nct": nct, "title": idm.get("briefTitle") or "", "status": status,
                        "summary": (desc.get("briefSummary") or "")[:1500],
                        "url": f"https://clinicaltrials.gov/study/{nct}" if nct else None,
                        "phase": (ps.get("designModule", {}).get("phases") or [None])[0]})
        return out
    except Exception:
        return []

def uniprot_lookup(name):
    try:
        url = "https://rest.uniprot.org/uniprotkb/search?" + urllib.parse.urlencode(
            {"query": f"gene:{name} AND organism_id:9606", "format": "json", "size": "1",
             "fields": "accession,protein_name,gene_names,cc_function"})
        d = json.loads(http_get(url, tries=2, timeout=20)); time.sleep(0.3)
        r = (d.get("results") or [None])[0]
        if not r: return None
        fn = ""
        for c in r.get("comments", []) or []:
            if c.get("commentType") == "FUNCTION":
                fn = " ".join(t.get("value", "") for t in c.get("texts", []))[:600]
        pn = (((r.get("proteinDescription") or {}).get("recommendedName") or {}).get("fullName") or {}).get("value")
        return {"accession": r.get("primaryAccession"), "protein": pn, "function": fn,
                "url": f"https://www.uniprot.org/uniprotkb/{r.get('primaryAccession')}"}
    except Exception:
        return None

def ncbi_gene_lookup(symbol):
    try:
        q = {"db": "gene", "term": f"{symbol}[sym] AND human[orgn]", "retmode": "json", "retmax": "1"}
        q.update(eutils_common())
        d = json.loads(http_get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?" + urllib.parse.urlencode(q)))
        time.sleep(RATE)
        gid = (d.get("esearchresult", {}).get("idlist") or [None])[0]
        if not gid: return None
        q2 = {"db": "gene", "id": gid, "retmode": "json"}; q2.update(eutils_common())
        s = json.loads(http_get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?" + urllib.parse.urlencode(q2)))
        time.sleep(RATE)
        r = s.get("result", {}).get(gid, {})
        return {"gene_id": gid, "symbol": r.get("name"), "description": r.get("description"),
                "summary": (r.get("summary") or "")[:600], "url": f"https://www.ncbi.nlm.nih.gov/gene/{gid}"}
    except Exception:
        return None

# ------------------------------------------------------------------ Per-workbench vector library (SQLite)
def lib_path(wb):
    d = os.path.join(BASE, wb); os.makedirs(d, exist_ok=True)
    return os.path.join(d, "library.db")

def lib_conn(wb):
    import sqlite3
    c = sqlite3.connect(lib_path(wb), timeout=30)
    c.execute("""CREATE TABLE IF NOT EXISTS papers(
        key TEXT PRIMARY KEY, pmid TEXT, doi TEXT, title TEXT, journal TEXT, year TEXT,
        source TEXT, is_preprint INT, url TEXT, first_seen TEXT, last_seen TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS chunks(
        id INTEGER PRIMARY KEY AUTOINCREMENT, paper_key TEXT, pmid TEXT, title TEXT,
        text TEXT, emb TEXT, chunk_hash TEXT UNIQUE, added TEXT)""")
    c.execute("CREATE INDEX IF NOT EXISTS ix_chunks_paper ON chunks(paper_key)")
    return c

def lib_known_keys(wb):
    try:
        c = lib_conn(wb); ks = set(r[0] for r in c.execute("SELECT key FROM papers")); c.close(); return ks
    except Exception:
        return set()

def lib_upsert_paper(c, p, today):
    k = paper_key(p)
    row = c.execute("SELECT first_seen FROM papers WHERE key=?", (k,)).fetchone()
    if row:
        c.execute("UPDATE papers SET last_seen=? WHERE key=?", (today, k))
    else:
        c.execute("INSERT INTO papers(key,pmid,doi,title,journal,year,source,is_preprint,url,first_seen,last_seen) "
                  "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                  (k, p.get("pmid"), p.get("doi"), p.get("title"), p.get("journal"), p.get("year"),
                   p.get("source"), 1 if p.get("is_preprint") else 0, p.get("url"), today, today))
    return k

def lib_add_chunk(c, pk, pmid, title, text, emb, today):
    hh = hashlib.sha1((pk + "|" + text).encode()).hexdigest()
    try:
        c.execute("INSERT OR IGNORE INTO chunks(paper_key,pmid,title,text,emb,chunk_hash,added) VALUES(?,?,?,?,?,?,?)",
                  (pk, pmid, title, text, json.dumps(emb), hh, today))
        return c.total_changes
    except Exception:
        return 0

def lib_search(wb, query, limit=25, qemb=None):
    """Text + optional embedding search over the library."""
    import sqlite3
    try:
        c = lib_conn(wb)
    except Exception:
        return {"papers": [], "chunks": []}
    rows = c.execute("SELECT paper_key,pmid,title,text,emb FROM chunks WHERE text LIKE ? LIMIT 400",
                     ("%" + query.replace("%", "") + "%",)).fetchall()
    scored = []
    if qemb:
        for pk, pmid, title, text, emb in rows:
            try: s = cosine(qemb, json.loads(emb))
            except Exception: s = 0.0
            scored.append((s, pk, pmid, title, text))
        scored.sort(reverse=True)
    else:
        scored = [(0.0, pk, pmid, title, text) for (pk, pmid, title, text, emb) in rows]
    chunks = [{"paper_key": pk, "pmid": pmid, "title": title, "text": text[:400], "score": round(s, 3)}
              for s, pk, pmid, title, text in scored[:limit]]
    papers = [dict(zip(["key", "pmid", "doi", "title", "journal", "year", "source", "is_preprint", "url"], r))
              for r in c.execute("SELECT key,pmid,doi,title,journal,year,source,is_preprint,url FROM papers "
                                 "WHERE title LIKE ? ORDER BY last_seen DESC LIMIT ?",
                                 ("%" + query.replace("%", "") + "%", limit)).fetchall()]
    c.close()
    return {"papers": papers, "chunks": chunks}

def chunk(text, size=1100, overlap=150):
    text = re.sub(r"\s+", " ", text).strip()
    if not text: return []
    out, i = [], 0
    while i < len(text):
        out.append(text[i:i + size]); i += size - overlap
    return out[:40]

def embed(texts):
    d = http_post(EMBED_PORT, "/v1/embeddings", {"input": texts})
    return [row["embedding"] for row in d["data"]]

def cosine(a, b):
    s = sum(x * y for x, y in zip(a, b))
    na = sum(x * x for x in a) ** 0.5; nb = sum(y * y for y in b) ** 0.5
    return s / (na * nb) if na and nb else 0.0

def rerank(query, docs):
    try:
        d = http_post(RERANK_PORT, "/v1/rerank", {"query": query, "documents": docs})
        return [(r["index"], r["relevance_score"]) for r in d["results"]]
    except Exception:
        return [(i, 0.0) for i in range(len(docs))]

def synthesize(question, context_blocks, workbench_label, log=None):
    ctx = "\n\n".join(f"[PMID {b['pmid']}] {b['title']}\n{b['text']}" for b in context_blocks)
    sys_p = ("You are a biomedical literature assistant for a research workbench. "
             "Answer ONLY from the provided sources. Every factual sentence MUST end with one or more "
             "citations like [PMID 12345678]. If the sources do not support a claim, say so. "
             "Include a short 'Evidence strength' note (how many studies, sample types, consistency) and a "
             "'Conflicting findings' note when sources disagree. Do not give medical advice. "
             "This is research triage of published literature, not clinical guidance.")
    user_p = f"Workbench: {workbench_label}\nQuestion: {question}\n\nSources:\n{ctx}\n\nWrite the answer with inline [PMID ...] citations."
    txt, m = chat("gpt-oss-20b", sys_p, user_p, lambda _m: None if log is None else log(_m),
                  max_tokens=1800, temperature=0.2, timeout=2400, reasoning_effort="low")
    return txt, m.get("gen_tps")

def set_status(jobpath, **kw):
    try:
        st = json.load(open(jobpath))
    except Exception:
        st = {}
    st.update(kw); st["updated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    tmp = jobpath + ".tmp"; json.dump(st, open(tmp, "w")); os.replace(tmp, jobpath)

def process(jobfile):
    job = json.load(open(jobfile))
    kind = job.get("kind", "qa")
    jid = job["id"]; wb = job["workbench"]
    wbdir = os.path.join(BASE, wb); os.makedirs(wbdir, exist_ok=True)
    jobpath = os.path.join(wbdir, jid + ".json")
    try:
        if kind == "deep":
            run_deep(job, jid, wb, jobpath)
        elif kind == "methods_refresh":
            run_methods_refresh(job, jid, wb, jobpath)
        elif kind == "method_deepdive":
            run_method_deepdive(job, jid, wb, jobpath)
        else:
            run_qa(job, jid, wb, jobpath)
    except Exception as e:
        base = {k: job.get(k) for k in ("question", "label", "created", "user", "method")}
        set_status(jobpath, id=jid, workbench=wb, kind=kind, status="error", stage="error",
                   error=str(e), trace=traceback.format_exc()[-800:], **base)
    finally:
        try: os.remove(jobfile)
        except Exception: pass

def run_qa(job, jid, wb, jobpath, seed_refs=None, kind="qa"):
    q = job["question"]; label = job.get("label", wb)
    def prog(p, stage, **kw): set_status(jobpath, id=jid, workbench=wb, question=q, label=label, kind=kind,
                                          created=job.get("created"), user=job.get("user"), method=job.get("method"),
                                          status="running", progress=p, stage=stage, **kw)
    t0 = time.time()
    qa_logs = []
    def qlog(m): qa_logs.append(f"{time.strftime('%H:%M:%S', time.gmtime())} {m}")
    if True:
        prog(5, "searching PubMed and Europe PMC")
        term = job.get("search_term") or q      # deep-dive: search by method name, not the long prompt
        pmids = esearch(term, 12)
        epmc = europepmc_search(term, 10)
        if not pmids and not epmc and term != q:
            pmids = esearch(q, 12); epmc = europepmc_search(q, 10)
        seeds = [str(x) for x in (job.get("seed_pmids") or []) if str(x).isdigit()]
        pmids = list(dict.fromkeys(seeds + list(pmids)))[:15]
        meta = esummary(pmids) if pmids else {}
        prog(25, "fetching abstracts")
        abs_by_pmid = efetch_abstracts(pmids) if pmids else {}
        papers = {}
        for pid in pmids:
            m = meta.get(pid, {})
            papers[pid] = {"pmid": pid, "title": m.get("title", ""), "year": (m.get("pubdate", "") or "")[:4],
                           "journal": m.get("fulljournalname") or m.get("source"), "abstract": abs_by_pmid.get(pid, ""),
                           "pmcid": None, "isOA": False, "authors": m.get("sortfirstauthor")}
        for r in epmc:
            pid = r.get("pmid")
            if not pid:
                pid = "PMC:" + (r.get("pmcid") or r.get("title", "")[:20])
            if pid in papers:
                papers[pid].update({k: v for k, v in r.items() if v and not papers[pid].get(k)})
            else:
                papers[pid] = r
        if seed_refs:
            prog(40, "following citations one hop")
            ref_pmids = [r["pmid"] for r in seed_refs if r.get("pmid")][:10]
            if ref_pmids:
                rmeta = esummary(ref_pmids)
                rabs = efetch_abstracts(ref_pmids)
                for pid in ref_pmids:
                    if pid in papers:
                        continue
                    m = rmeta.get(pid, {})
                    papers[pid] = {"pmid": pid, "title": m.get("title", ""), "year": (m.get("pubdate", "") or "")[:4],
                                   "journal": m.get("fulljournalname") or m.get("source"), "abstract": rabs.get(pid, ""),
                                   "pmcid": None, "isOA": False, "via": "citation"}
        prog(45, "fetching open-access full text")
        oa_done = 0
        for p in papers.values():
            if oa_done >= 6:
                break
            if p.get("isOA") and p.get("pmcid"):
                ft = europepmc_fulltext(p["pmcid"])
                if ft:
                    p["fulltext"] = ft[:18000]
                    oa_done += 1
        # Build chunks (abstracts always; full text when OA)
        blocks = []
        for p in papers.values():
            pid = p.get("pmid") or p.get("pmcid") or "?"
            src = (p.get("fulltext") or p.get("abstract") or "")
            for ch in chunk(src):
                blocks.append({"pmid": pid, "title": p.get("title", ""), "text": ch})
        if not blocks:
            raise RuntimeError("no abstracts or full text retrieved for this query")
        if len(blocks) > 80:
            blocks = blocks[:80]
        prog(60, f"embedding {len(blocks)} chunks")
        qemb = embed([q])[0]
        cemb = embed([b["text"] for b in blocks])
        for b, e in zip(blocks, cemb): b["cos"] = cosine(qemb, e)
        blocks.sort(key=lambda b: b["cos"], reverse=True)
        top = blocks[:16]
        prog(78, "reranking with local reranker")
        rr = rerank(q, [b["text"] for b in top])
        order = sorted(rr, key=lambda x: x[1], reverse=True)
        chosen = [top[i] for i, _ in order[:8]]
        prog(88, "synthesizing with local gpt-oss-20b (CPU; this is the slow step)")
        answer, tps = synthesize(q, chosen, label, log=qlog)
        if not answer.strip():
            raise RuntimeError("synthesizer returned an empty answer twice (see log)")
        cited = sorted(set(re.findall(r"\d{4,9}", " ".join(re.findall(r"PMID[:\s]*[\d,\s]*\d", answer)))))
        sources = []
        for pid in {b["pmid"] for b in chosen} | set(cited):
            p = papers.get(pid) or next((x for x in papers.values() if x.get("pmid") == pid), {})
            sources.append({"pmid": pid, "title": p.get("title", ""), "year": p.get("year") or p.get("pubYear"),
                            "journal": p.get("journal"), "isOA": bool(p.get("isOA")),
                            "url": f"https://pubmed.ncbi.nlm.nih.gov/{pid}/" if pid.isdigit() else
                                   (f"https://europepmc.org/article/PMC/{p.get('pmcid')}" if p.get("pmcid") else ""),
                            "cited_in_answer": pid in cited})
        sources.sort(key=lambda s: (not s["cited_in_answer"], s["pmid"]))
        set_status(jobpath, id=jid, workbench=wb, question=q, label=label, created=job.get("created"),
                   user=job.get("user"), status="done", progress=100, stage="done",
                   answer=answer, sources=sources, gen_tps=tps, pmids_found=len(papers),
                   chunks=len(blocks), elapsed_s=round(time.time() - t0, 1),
                   model="gpt-oss-20b", embed_model="qwen3-embedding-0.6b", rerank_model="qwen3-reranker-0.6b",
                   log=qa_logs)

# ----------------------------------------------------------------- New methods track (DNA/RNA methods catalog)
METHOD_CATEGORIES = [
    ("CRISPR nuclease", "new CRISPR Cas nuclease variant OR novel Cas enzyme genome editing"),
    ("Base editing", "base editor cytosine adenine genome editing new"),
    ("Prime editing", "prime editing pegRNA new variant efficiency"),
    ("Epigenome editing", "epigenome editing CRISPRa CRISPRi dCas9 methylation new"),
    ("RNA editing", "RNA editing ADAR programmable new method"),
    ("Delivery", "lipid nanoparticle OR AAV delivery genome editing in vivo new"),
    ("Off-target / prediction", "CRISPR off-target detection prediction new method"),
    ("Sequencing / assay", "new sequencing method OR single-cell assay OR long-read genomics"),
]

def catalog_path():
    d = os.path.join(BASE, "methods"); os.makedirs(d, exist_ok=True)
    return os.path.join(d, "catalog.json")

def load_catalog():
    try:
        return json.load(open(catalog_path()))
    except Exception:
        return {"methods": [], "last_refresh": None}

def save_catalog(cat):
    p = catalog_path(); tmp = p + ".tmp"; json.dump(cat, open(tmp, "w"), indent=1); os.replace(tmp, p)

def llm_json(instance, system_p, user_p, log, max_tokens=700):
    txt, _ = chat(instance, system_p + " /no_think", user_p, log, max_tokens=max_tokens, temperature=0.1, timeout=600)
    txt = re.sub(r"<think>.*?</think>", "", txt, flags=re.S)
    m = re.search(r"```(?:json)?\s*(.*?)```", txt, re.S)
    if m: txt = m.group(1)
    a = txt.find("["); b = txt.rfind("]")
    if a >= 0 and b > a:
        try:
            return json.loads(txt[a:b + 1])
        except Exception:
            pass
    return []

EXTRACT_SYS = ("You extract structured entries about DNA/RNA laboratory methods from recent paper titles and abstracts. "
               "Return ONLY a JSON array. Each element: {\"method\": short name, \"type\": one of "
               "[CRISPR nuclease, Base editing, Prime editing, Epigenome editing, RNA editing, Delivery, "
               "Off-target, Sequencing/assay, Other], \"mechanism\": one sentence, \"targeting\": PAM or targeting "
               "constraint if any else \"\", \"efficiency_specificity\": short note or \"\", \"maturity\": one of "
               "[in vitro, in vivo, clinical, unknown], \"key_pmids\": [list of PMIDs you saw], \"key_dois\": [list], "
               "\"note\": short}. Only include genuinely named/new methods or clear variants; skip reviews that name no "
               "specific new method. Do not invent PMIDs \u2014 use only the PMIDs/DOIs given.")

def run_methods_refresh(job, jid, wb, jobpath):
    overrides = job.get("models") or {}
    # resident planner model: better extraction than qwen2.5-1.5b and no extra model to start
    extractor = (overrides or {}).get("screener") or "qwen3-4b-instruct"
    if extractor not in catalog(): extractor = "qwen3-4b-instruct"
    logs = []
    def log(m): logs.append(f"{time.strftime('%H:%M:%S', time.gmtime())} {m}")
    def prog(pc, stage, **kw): set_status(jobpath, id=jid, workbench=wb, kind="methods_refresh",
                                          created=job.get("created"), user=job.get("user"),
                                          status="running", progress=pc, stage=stage,
                                          extractor=extractor, log=logs[-10:], **kw)
    t0 = time.time()
    extractor_was_active = unit_active(extractor)
    cat = load_catalog()
    existing = {m["method"].lower(): m for m in cat.get("methods", [])}
    today = time.strftime("%Y-%m-%d", time.gmtime())
    found = 0; seen_papers = 0; ncat = len(METHOD_CATEGORIES)
    for i, (label, term) in enumerate(METHOD_CATEGORIES):
        pct = 5 + int(85 * i / ncat)
        prog(pct, f"scanning: {label}")
        # PubMed recent + Europe PMC incl. preprints
        pmids = []
        try:
            q = {"db": "pubmed", "term": term, "retmax": "4", "retmode": "json", "sort": "date"}
            q.update(eutils_common())
            dd = json.loads(http_get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?" + urllib.parse.urlencode(q)))
            time.sleep(RATE); pmids = dd.get("esearchresult", {}).get("idlist", [])
        except Exception:
            pmids = []
        meta = esummary(pmids) if pmids else {}
        abs_by = efetch_abstracts(pmids) if pmids else {}
        epmc = []
        try:
            epmc = europepmc_search_ex(term, 4)
        except Exception:
            epmc = []
        lines = []
        for pid in pmids:
            m = meta.get(pid, {})
            lines.append({"pmid": pid, "doi": "", "title": m.get("title", ""),
                          "date": m.get("pubdate", ""), "abstract": abs_by.get(pid, "")[:500], "preprint": False})
        for r in epmc:
            lines.append({"pmid": r.get("pmid") or "", "doi": r.get("doi") or "", "title": r.get("title", ""),
                          "date": r.get("date", ""), "abstract": (r.get("abstract") or "")[:500],
                          "preprint": bool(r.get("is_preprint"))})
        seen_papers += len(lines)
        if not lines:
            continue
        user_p = f"Category hint: {label}\nPapers:\n" + "\n\n".join(
            f"PMID {ln['pmid'] or '-'} DOI {ln['doi'] or '-'} ({ln['date']}{', preprint' if ln['preprint'] else ''}): "
            f"{ln['title']}\n{ln['abstract']}" for ln in lines)
        entries = llm_json(extractor, EXTRACT_SYS, user_p, log)
        # hallucination guard: keep only PMIDs/DOIs that were actually in the papers we handed the model
        given_p = {ln["pmid"] for ln in lines if ln["pmid"]}; given_d = {ln["doi"].lower() for ln in lines if ln["doi"]}
        for e in entries:
            e["key_pmids"] = [str(x) for x in (e.get("key_pmids") or []) if str(x) in given_p]
            e["key_dois"] = [x for x in (e.get("key_dois") or []) if isinstance(x, str) and x.lower() in given_d]
        TYPES = {"crispr nuclease": "CRISPR nuclease", "base editing": "Base editing", "prime editing": "Prime editing",
                 "epigenome editing": "Epigenome editing", "rna editing": "RNA editing", "delivery": "Delivery",
                 "off-target": "Off-target / prediction", "off-target / prediction": "Off-target / prediction",
                 "sequencing/assay": "Sequencing / assay", "sequencing / assay": "Sequencing / assay"}
        for e in entries:
            t = TYPES.get(str(e.get("type") or "").strip().lower())
            nm = str(e.get("method") or "").lower()
            if not t and "prime edit" in nm: t = "Prime editing"
            if not t and "base edit" in nm: t = "Base editing"
            if not t and ("adar" in nm or "rna edit" in nm): t = "RNA editing"
            if not t and "epigen" in nm: t = "Epigenome editing"
            e["type"] = t or ("Other" if str(e.get("type") or "") in ("", "Other") else label)
        for e in entries:
            name = (e.get("method") or "").strip()
            if not name:
                continue
            key = name.lower()
            is_pre = any(ln["preprint"] and (ln["pmid"] in (e.get("key_pmids") or []) or ln["doi"] in (e.get("key_dois") or [])) for ln in lines)
            if key in existing:
                ex = existing[key]
                ex["last_seen"] = today
                if ex.get("type") in (None, "", "Other") and e.get("type") not in (None, "", "Other"):
                    ex["type"] = e["type"]
                ex["key_pmids"] = sorted(set([str(x) for x in ((ex.get("key_pmids") or []) + (e.get("key_pmids") or [])) if str(x).isdigit()]))
                ex["key_dois"] = sorted(set((ex.get("key_dois") or []) + [x for x in (e.get("key_dois") or []) if x]))
                for f in ("mechanism", "targeting", "efficiency_specificity", "note"):
                    if not ex.get(f) and e.get(f):
                        ex[f] = e.get(f)
            else:
                existing[key] = {
                    "method": name, "type": e.get("type") or label, "mechanism": e.get("mechanism") or "",
                    "targeting": e.get("targeting") or "", "efficiency_specificity": e.get("efficiency_specificity") or "",
                    "maturity": e.get("maturity") or "unknown",
                    "key_pmids": sorted(set(str(x) for x in (e.get("key_pmids") or []) if str(x).isdigit())),
                    "key_dois": sorted(set(x for x in (e.get("key_dois") or []) if x)),
                    "note": e.get("note") or "", "has_preprint": is_pre,
                    "first_seen": today, "last_seen": today,
                }
                found += 1
    cat["methods"] = sorted(existing.values(), key=lambda m: (m.get("type", ""), m["method"].lower()))
    cat["last_refresh"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    save_catalog(cat)
    if not extractor_was_active and extractor not in RESIDENT_SMALL and unit_active(extractor):
        ok, msg = sysctl("stop", extractor)   # ad-hoc extractor: don't leave it resident
        log(f"stopped ad-hoc extractor {extractor} ({'ok' if ok else msg})")
    set_status(jobpath, id=jid, workbench=wb, kind="methods_refresh", created=job.get("created"),
               user=job.get("user"), status="done", progress=100, stage="done",
               new_methods=found, total_methods=len(cat["methods"]), papers_scanned=seen_papers,
               elapsed_s=round(time.time() - t0, 1), model=extractor, log=logs)

def run_method_deepdive(job, jid, wb, jobpath):
    method = job.get("method", "")
    cat = load_catalog()
    entry = next((m for m in cat.get("methods", []) if m["method"].lower() == method.lower()), None)
    seed_pmids = (entry.get("key_pmids") if entry else []) or []
    # Build the question if not supplied.
    if not job.get("question"):
        job["question"] = (f"Summarize the method \"{method}\": mechanism, targeting constraints, "
                           f"efficiency and specificity, maturity (in vitro / in vivo / clinical), and open limitations.")
    job["label"] = f"New methods \u2014 {method}"
    job["search_term"] = method
    job["seed_pmids"] = seed_pmids[:5]
    # One hop of citations from the seed papers.
    seed_refs = []
    for pid in seed_pmids[:3]:
        seed_refs += europepmc_references("MED", pid, 12)
    run_qa(job, jid, wb, jobpath, seed_refs=seed_refs, kind="method_deepdive")


# ------------------------------------------------------------------ Deep multi-model research pipeline
PLAN_SYS = ("You are a biomedical research planner. Given a question, return ONLY JSON: "
            "{\"subqueries\":[3-5 focused literature search strings], "
            "\"entities\":[gene/protein symbols or key terms to look up, upper-case gene symbols if any]}. "
            "No prose.")
SYNTH_SYS = ("You are a biomedical literature synthesizer. Answer ONLY from the provided sources. End every factual "
             "sentence with citations like [PMID 12345678] (use the PMID shown; if only a DOI/NCT is given cite "
             "[DOI ...] or [NCT ...]). Add an 'Evidence strength' note and a 'Conflicting findings' note. Do not give "
             "medical advice; this is research triage of published literature.")
VERIFY_SYS = ("You are an independent verifier from a different model family. You are given an ANSWER with citations and "
              "the SOURCE texts. For each claim, check whether the cited source text supports it. Return a concise "
              "report: list any claims that are unsupported, over-stated, or mis-cited (quote the claim), then an "
              "overall verdict line 'VERDICT: supported' / 'VERDICT: partially supported' / 'VERDICT: unsupported'. "
              "Do not add new claims; only audit the given answer against the given sources.")

def parse_plan(txt):
    a = txt.find("{"); b = txt.rfind("}")
    if a >= 0 and b > a:
        try:
            d = json.loads(txt[a:b + 1])
            return (d.get("subqueries") or [])[:5], (d.get("entities") or [])[:6]
        except Exception:
            pass
    return [], []

def safe(log, name, default, fn, *args, **kw):
    """One flaky public source (HTTP 429/503, timeouts) must not fail the whole job: log and continue."""
    try:
        r = fn(*args, **kw)
        return default if r is None and default is not None else r
    except Exception as e:
        log(f"source {name} failed, continuing without it: {e.__class__.__name__}: {str(e)[:120]}")
        return default

def run_deep(job, jid, wb, jobpath):
    q = job["question"]; label = job.get("label", wb); overrides = job.get("models") or {}
    mailto = NCBI_EMAIL or None
    models_used = {}; stages = {}; logs = []; peak = [0.0]
    def used_gb():
        try:
            tot = avail = 0
            for ln in open("/proc/meminfo"):
                if ln.startswith("MemTotal:"): tot = int(ln.split()[1])
                if ln.startswith("MemAvailable:"): avail = int(ln.split()[1])
            return (tot - avail) / (1024 * 1024)
        except Exception:
            return 0.0
    def log(m): logs.append(f"{time.strftime('%H:%M:%S', time.gmtime())} {m}")
    last = [time.time()]
    def prog(pc, stage, **kw):
        peak[0] = max(peak[0], used_gb())
        set_status(jobpath, id=jid, workbench=wb, question=q, label=label, kind="deep",
                   created=job.get("created"), user=job.get("user"), status="running", progress=pc,
                   stage=stage, models=overrides or ROLE_DEFAULTS, ram_peak_gb=round(peak[0], 1),
                   log=logs[-12:], **kw)
    def mark(name):
        stages[name] = round(time.time() - last[0], 1); last[0] = time.time()
    t0 = time.time()

    # 1) plan / query expansion (small resident model)
    prog(5, "planning: query expansion (planner)")
    planner = resolve("planner", overrides)
    plan_txt, pm = chat(planner, PLAN_SYS, f"Research question: {q}", log, max_tokens=400, temperature=0.3)
    subqueries, entities = parse_plan(plan_txt)
    models_used["planner"] = pm; mark("plan")
    log(f"subqueries={len(subqueries)} entities={entities}")

    # 2) entity lookups (UniProt + NCBI Gene) - best effort
    prog(14, "entity lookups (UniProt / NCBI Gene)")
    entity_cards = []
    for e in entities:
        if not re.match(r"^[A-Za-z0-9\-]{2,15}$", e): continue
        g = safe(log, "NCBI Gene", None, ncbi_gene_lookup, e); u = safe(log, "UniProt", None, uniprot_lookup, e)
        if g or u: entity_cards.append({"query": e, "gene": g, "uniprot": u})
        if len(entity_cards) >= 4: break
    mark("entities")

    # 3) multi-source retrieval
    prog(26, "searching PubMed / Europe PMC / OpenAlex / Crossref / S2 / ClinicalTrials")
    papers = {}
    def add(ps):
        for p in ps:
            k = paper_key(p)
            if k in papers:
                for f in ("abstract", "doi", "pmid", "journal", "year"):
                    if not papers[k].get(f) and p.get(f): papers[k][f] = p[f]
            else:
                papers[k] = p
    terms = [q] + subqueries[:3]
    for ti, term in enumerate(terms):
        pm_ids = safe(log, "PubMed search", [], esearch, term, 8)
        if pm_ids:
            meta = safe(log, "PubMed summary", {}, esummary, pm_ids); ab = safe(log, "PubMed abstracts", {}, efetch_abstracts, pm_ids)
            add([_norm_paper(pmid=pid, title=meta.get(pid, {}).get("title", ""),
                             abstract=ab.get(pid, ""), year=(meta.get(pid, {}).get("pubdate", "") or "")[:4],
                             journal=meta.get(pid, {}).get("fulljournalname"), source="PubMed",
                             url=f"https://pubmed.ncbi.nlm.nih.gov/{pid}/") for pid in pm_ids])
        add([_norm_paper(pmid=r.get("pmid"), doi=r.get("doi"), pmcid=r.get("pmcid"), title=r.get("title") or "",
                         abstract=r.get("abstract") or "", year=r.get("year"), journal=r.get("journal"),
                         source="EuropePMC", is_preprint=r.get("is_preprint"), isOA=r.get("isOA"))
             for r in safe(log, "Europe PMC", [], europepmc_search_ex, term, 8)])
        add(safe(log, "OpenAlex", [], openalex_search, term, 6, mailto))
        add(safe(log, "Crossref", [], crossref_search, term, 5, mailto))
        if ti == 0:
            add(safe(log, "Semantic Scholar", [], semantic_scholar_search, term, 6))
    clinical = safe(log, "ClinicalTrials.gov", [], clinicaltrials_search, q, 6)
    mark("retrieval")
    log(f"papers after retrieval: {len(papers)}")

    # 4) citation graph (OpenAlex, 1-2 hops) from the most-cited seeds
    prog(40, "citation graph (OpenAlex, 1 hop)")
    seed_dois = [p["doi"] for p in sorted(papers.values(), key=lambda x: -(x.get("cited") or 0))[:5] if p.get("doi")]
    if seed_dois:
        add(safe(log, "OpenAlex citations", [], openalex_citation_graph, seed_dois, hops=1, per=8, mailto=mailto))
    mark("citation_graph")
    log(f"papers after citation graph: {len(papers)}")

    # 5) OA full text for a few
    prog(50, "fetching open-access full text")
    oa = 0
    for p in papers.values():
        if oa >= 5: break
        if p.get("isOA") and p.get("pmcid"):
            ft = safe(log, "Europe PMC full text", None, europepmc_fulltext, p["pmcid"])
            if ft: p["fulltext"] = ft[:16000]; oa += 1
    mark("fulltext")

    # 6) living-review + vector library (dedup + embed new chunks)
    prog(60, "updating vector library (dedup, embeddings)")
    known = lib_known_keys(wb)
    new_keys = [k for k in papers if k not in known]
    today = time.strftime("%Y-%m-%d", time.gmtime())
    blocks = []
    for k, p in papers.items():
        src = p.get("fulltext") or p.get("abstract") or ""
        for ch in chunk(src):
            blocks.append({"key": k, "pmid": p.get("pmid") or p.get("doi") or p.get("pmcid") or "?",
                           "title": p.get("title", ""), "text": ch})
    if not blocks:
        raise RuntimeError("no abstracts/full text retrieved")
    if len(blocks) > 120: blocks = blocks[:120]
    embs = embed([b["text"] for b in blocks])
    for b, e in zip(blocks, embs): b["emb"] = e
    import sqlite3
    c = lib_conn(wb)
    added = 0
    for k, p in papers.items():
        lib_upsert_paper(c, p, today)
    for b in blocks:
        added += lib_add_chunk(c, b["key"], b["pmid"], b["title"], b["text"], b["emb"], today)
    c.commit(); c.close()
    models_used["embed"] = {"instance": resolve("embed", overrides), "chunks": len(blocks)}
    mark("library")
    log(f"new papers this run: {len(new_keys)}; chunks embedded: {len(blocks)}; stored new: {added}")

    # 7) retrieve + rerank
    prog(72, "reranking (reranker)")
    qemb = embed([q])[0]
    for b in blocks: b["cos"] = cosine(qemb, b["emb"])
    blocks.sort(key=lambda b: b["cos"], reverse=True)
    top = blocks[:18]
    rr = rerank(q, [b["text"] for b in top])
    order = sorted(rr, key=lambda x: x[1], reverse=True)
    chosen = [top[i] for i, _ in order[:9]]
    models_used["rerank"] = {"instance": resolve("rerank", overrides), "candidates": len(top)}
    mark("rerank")

    # 8) synthesis (big: gpt-oss)
    prog(80, "synthesizing (synthesizer; slow CPU step)")
    ctx_txt = "\n\n".join(f"[PMID {b['pmid']}] {b['title']}\n{b['text']}" for b in chosen)
    if clinical:
        ctx_txt += "\n\n" + "\n".join(f"[NCT {t['nct']}] {t['title']} ({t.get('status')}): {t['summary'][:400]}" for t in clinical[:4] if t.get("nct"))
    synth = resolve("synthesizer", overrides)
    answer, sm = chat(synth, SYNTH_SYS,
                      f"Workbench: {label}\nQuestion: {q}\n\nSources:\n{ctx_txt}\n\nWrite the answer with inline citations.",
                      log, max_tokens=1600, temperature=0.2, reasoning_effort="low")
    models_used["synthesizer"] = sm; mark("synthesis")

    # 9) verification (big, different family: swap in)
    prog(90, "verifying claims (swapping in verifier)")
    verifier = resolve("verifier", overrides)
    verification = ""; vm = None
    try:
        # keep the prompt inside the verifier's context window (~3.2 chars/token, leave room for the reply)
        vctx = int(model_info(verifier).get("ctx") or 8192)
        budget_chars = max(4000, int((vctx - 1400) * 3.2) - len(answer) - len(VERIFY_SYS))
        src_txt = ctx_txt if len(ctx_txt) <= budget_chars else ctx_txt[:budget_chars] + "\n[...sources trimmed to fit the verifier context...]"
        verification, vm = chat(verifier, VERIFY_SYS,
                                f"ANSWER:\n{answer}\n\nSOURCE TEXTS:\n{src_txt}", log, max_tokens=1100, temperature=0.1,
                                continuations=1)
        if not verification.strip():
            log(f"verifier {verifier}: empty report, retrying with a compact prompt")
            verification, vm = chat(verifier, VERIFY_SYS + " Be brief.",
                                    f"ANSWER:\n{answer}\n\nSOURCE TEXTS:\n{src_txt[:budget_chars // 2]}", log,
                                    max_tokens=800, temperature=0.1, continuations=0)
        if not verification.strip():
            verification = f"(verifier {verifier} returned no text after a retry; see log)"
        log(f"verifier {verifier}: stored report {len(verification)} chars")
        models_used["verifier"] = vm
    except Exception as e:
        verification = f"(verifier unavailable: {e})"
        models_used["verifier"] = {"instance": verifier, "error": str(e)}
    mark("verification")

    # 10) restore default synthesizer so the console's big model is back
    prog(96, "restoring default model")
    try:
        restore_residents(synth, log)
    except Exception as e:
        log(f"could not restore {synth}: {e}")
    mark("restore")

    cited = sorted(set(re.findall(r"\d{4,9}", " ".join(re.findall(r"PMID[:\s]*[\d,\s]*\d", answer)))))
    sources = []
    for k, p in papers.items():
        pid = p.get("pmid") or p.get("doi") or k
        sources.append({"pmid": p.get("pmid") or pid, "title": p.get("title", ""), "year": p.get("year"),
                        "journal": p.get("journal"), "source": p.get("source"), "doi": p.get("doi"),
                        "is_preprint": bool(p.get("is_preprint")), "isOA": bool(p.get("isOA")),
                        "is_new": k in new_keys,
                        "url": p.get("url") or (f"https://pubmed.ncbi.nlm.nih.gov/{p['pmid']}/" if p.get("pmid") else
                               (f"https://doi.org/{p['doi']}" if p.get("doi") else "")),
                        "cited_in_answer": (str(p.get("pmid")) in cited) or bool(p.get("doi") and p["doi"].lower() in answer.lower())})
    sources.sort(key=lambda s: (not s["cited_in_answer"], not s["is_new"], str(s["pmid"])))
    # citation guard: PMIDs cited in the answer that were NOT among the retrieved sources (possible hallucination)
    known_pmids = {str(p.get("pmid")) for p in papers.values() if p.get("pmid")}
    unknown_citations = [c for c in cited if c not in known_pmids]
    if unknown_citations:
        log(f"citation guard: cited PMIDs not in retrieved sources: {unknown_citations}")
    set_status(jobpath, id=jid, workbench=wb, question=q, label=label, kind="deep", created=job.get("created"),
               user=job.get("user"), status="done", progress=100, stage="done",
               answer=answer, verification=verification, sources=sources, clinical=clinical,
               unknown_citations=unknown_citations, entity_cards=entity_cards, subqueries=subqueries,
               new_since_last=len(new_keys), papers_found=len(papers), chunks=len(blocks),
               stage_times=stages, models_used=models_used, ram_peak_gb=round(peak[0], 1),
               elapsed_s=round(time.time() - t0, 1), log=logs)

def cli_report(wb, jid):
    try:
        d = json.load(open(os.path.join(BASE, wb, jid + ".json")))
    except Exception as e:
        print(f"# Report unavailable\n\nCould not load job {jid}: {e}"); return
    L = []
    L.append(f"# Arcis research report")
    L.append("")
    L.append(f"**Workbench:** {d.get('label', wb)}  ")
    L.append(f"**Question:** {d.get('question','')}  ")
    L.append(f"**Generated:** {d.get('updated','')} (UTC) | kind: {d.get('kind','qa')}  ")
    mu = d.get("models_used") or {}
    if mu:
        parts = []
        for role, m in mu.items():
            if isinstance(m, dict) and m.get("instance"):
                t = f" ({m['seconds']}s" + (f", {m['gen_tps']:.1f} tok/s)" if m.get("gen_tps") else ")") if m.get("seconds") else ""
                parts.append(f"{role}: {m['instance']}{t}")
        if parts: L.append(f"**Models:** " + "; ".join(parts) + "  ")
    if d.get("ram_peak_gb"): L.append(f"**RAM peak:** {d['ram_peak_gb']} GB  ")
    if d.get("elapsed_s"): L.append(f"**Total time:** {d['elapsed_s']} s  ")
    L.append("")
    L.append("> Research triage of published literature. Research only, not medical advice. "
             "No genomics/sequence computation runs on any server.")
    L.append("")
    st = d.get("stage_times")
    if st:
        L.append("## Stage latency (s)"); L.append("")
        for k, v in st.items(): L.append(f"- {k}: {v}")
        L.append("")
    L.append("## Answer"); L.append(""); L.append(d.get("answer", "(none)")); L.append("")
    if d.get("verification"):
        L.append("## Independent verification"); L.append("")
        vm = (mu.get("verifier") or {}).get("instance")
        if vm: L.append(f"*Verifier model: {vm} (separate model family).*"); L.append("")
        L.append(d["verification"]); L.append("")
    ec = d.get("entity_cards") or []
    if ec:
        L.append("## Entities"); L.append("")
        for e in ec:
            g = e.get("gene") or {}; u = e.get("uniprot") or {}
            L.append(f"- **{e.get('query')}** — " + (g.get("description") or u.get("protein") or "")
                     + (f" (NCBI Gene {g.get('gene_id')})" if g.get("gene_id") else "")
                     + (f" (UniProt {u.get('accession')})" if u.get("accession") else ""))
        L.append("")
    cl = d.get("clinical") or []
    if cl:
        L.append("## Relevant clinical trials"); L.append("")
        for t in cl:
            if t.get("nct"): L.append(f"- [{t['nct']}]({t.get('url')}) — {t.get('title')} ({t.get('status')})")
        L.append("")
    L.append("## Bibliography"); L.append("")
    for i, sc in enumerate(d.get("sources", []), 1):
        tag = []
        if sc.get("cited_in_answer"): tag.append("cited")
        if sc.get("is_new"): tag.append("new")
        if sc.get("is_preprint"): tag.append("preprint")
        if sc.get("isOA"): tag.append("OA")
        meta = " ".join(filter(None, [sc.get("journal"), str(sc.get("year") or "")]))
        tg = (" [" + ", ".join(tag) + "]") if tag else ""
        pid = sc.get("pmid") or sc.get("doi") or "?"
        L.append(f"{i}. {sc.get('title') or pid} — {meta}. {sc.get('source') or ''} {pid}{tg}. {sc.get('url') or ''}")
    L.append("")
    print("\n".join(L))

def cli_search(wb, query):
    qemb = None
    try:
        qemb = embed([query])[0]
    except Exception:
        qemb = None
    print(json.dumps(lib_search(wb, query, 25, qemb)))


def main():
    load_cfg()
    os.makedirs(QUEUE, exist_ok=True)
    while True:
        jobs = sorted(glob.glob(os.path.join(QUEUE, "*.job.json")))
        if not jobs:
            time.sleep(2); continue
        for jf in jobs:
            try: process(jf)
            except Exception:
                try: os.remove(jf)
                except Exception: pass

if __name__ == "__main__":
    load_cfg()
    if len(sys.argv) >= 4 and sys.argv[1] == "search":
        cli_search(sys.argv[2], sys.argv[3])
    elif len(sys.argv) >= 4 and sys.argv[1] == "report":
        cli_report(sys.argv[2], sys.argv[3])
    else:
        main()
