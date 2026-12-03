#!/usr/bin/env python3
"""Arcis bot step 2b e2e: background helpers, uploads, voice. Prints status codes + short facts only; never secrets.
usage: e2e_bot_2b.py BASE ORIGIN STATEFILE [helpers] [uploads] [voice] [cleanup]
STATEFILE: {"user","password"} of a throwaway test_ account (rewritten with new password + TOTP secret)."""
import sys
import re, base64, hashlib, hmac, json, os, secrets, struct, sys, time, urllib.parse, urllib.request, urllib.error
BASE, ORIGIN, STATE = sys.argv[1:4]; MODES = set(sys.argv[4:]) or {"helpers", "uploads", "voice"}
cookie = {}; csrf = ""; results = []; T = {}

def req(method, path, body=None, use_csrf=True, extra=None):
    h = {"Content-Type": "application/json", "Origin": ORIGIN}
    if use_csrf and csrf: h["X-Coven-CSRF"] = csrf
    if cookie: h["Cookie"] = "; ".join(f"{k}={v}" for k, v in cookie.items())
    h.update(extra or {})
    r = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, method=method, headers=h)
    try: resp = urllib.request.urlopen(r, timeout=120); code, raw, hd = resp.status, resp.read(), resp.headers
    except urllib.error.HTTPError as e: code, raw, hd = e.code, e.read(), e.headers
    for v in hd.get_all("Set-Cookie") or []:
        n, _, rest = v.partition("="); val = rest.split(";")[0]
        if val: cookie[n] = val
        else: cookie.pop(n, None)
    try: j = json.loads(raw)
    except Exception: j = None
    return code, j

def check(label, got, want):
    ok = got in want if isinstance(want, list) else got == want
    results.append(ok); print(f"{'PASS' if ok else 'FAIL'}  {label}: {got} (want {want})", flush=True); return ok

def totp(sec):
    k = base64.b32decode(sec + "=" * ((8 - len(sec) % 8) % 8)); step = int(time.time()) // 30
    d = hmac.new(k, struct.pack(">Q", step), hashlib.sha1).digest(); o = d[19] & 15
    return "%06d" % ((struct.unpack(">I", d[o:o + 4])[0] & 0x7FFFFFFF) % 1000000)

def me():
    global csrf
    c, j = req("GET", "/coven/api/me")
    if c == 200: csrf = j["csrf"]

def login():
    st = json.load(open(STATE))
    if not st.get("secret"):
        c, _ = req("POST", "/coven/api/login", {"username": st["user"], "password": st["password"]}); check("login (initial)", c, 200)
        me(); newpw = secrets.token_urlsafe(18)
        c, _ = req("POST", "/coven/api/password", {"current": st["password"], "new": newpw}); check("password change", c, 200)
        me(); c, j = req("GET", "/coven/api/totp/setup"); sec = j["secret"]
        c, _ = req("POST", "/coven/api/totp/confirm", {"code": totp(sec)}); check("totp enroll", c, 200)
        fd = os.open(STATE, os.O_WRONLY | os.O_TRUNC); os.write(fd, json.dumps({"user": st["user"], "password": newpw, "secret": sec}).encode()); os.close(fd)
        req("POST", "/coven/api/logout", {}); cookie.clear()
        st = {"user": st["user"], "password": newpw, "secret": sec}
    time.sleep(31 - int(time.time()) % 30)
    c, _ = req("POST", "/coven/api/login", {"username": st["user"], "password": st["password"], "code": totp(st["secret"])}); check("login password+totp", c, 200)
    me()

def chat(cid, text, label, timeout=900):
    c, j = req("POST", "/coven/api/bot/send", {"conv": cid, "text": text, "model": "gpt-oss-20b"}); check(f"{label}: send", c, 200)
    mid = j["msg"]; t0 = time.time()
    while True:
        time.sleep(1); c, p = req("GET", f"/coven/api/bot/poll?msg={mid}&since=0")
        if (p or {}).get("done") or time.time() - t0 > timeout: break
    secs = round(time.time() - t0, 1); T[label] = secs
    c, j = req("GET", f"/coven/api/bot/conv?id={cid}"); m = next(x for x in j["msgs"] if x["id"] == mid)
    print(f"      {label}: {m['status']} in {secs}s; tools={[e['name'] for e in m['meta'].get('tools', [])]}; memory={m['meta'].get('memory')}; reply: {m['content'][:260]!r}", flush=True)
    return m


def wait_poll(mid, timeout=900):
    t0 = time.time()
    while time.time() - t0 < timeout:
        time.sleep(1); c, p = req("GET", f"/coven/api/bot/poll?msg={mid}&since=0")
        if (p or {}).get("done"): break
    return round(time.time() - t0, 1)

def get_msg(cid, mid):
    c, j = req("GET", f"/coven/api/bot/conv?id={cid}"); return next(x for x in j["msgs"] if x["id"] == mid), j

for path in ("helpers", "uploads"):
    c, _ = req("GET", "/coven/api/bot/" + path); check(f"{path} without session", c, 401)
login()

if "cleanup" in MODES:
    c, j = req("GET", "/coven/api/bot/convs")
    for cv in j["convs"]: req("POST", "/coven/api/bot/conv/delete", {"id": cv["id"]})
    c, j = req("GET", "/coven/api/bot/uploads")
    for u in (j or {}).get("uploads", []): req("POST", "/coven/api/bot/uploads/delete", {"id": u["id"]})
    c, j = req("GET", "/coven/api/bot/memory")
    for f in j["facts"]: req("POST", "/coven/api/bot/memory/delete", {"id": f["id"]})
    c1, a = req("GET", "/coven/api/bot/convs"); c2, u = req("GET", "/coven/api/bot/uploads")
    check("cleanup: nothing left", (len(a["convs"]), len((u or {}).get("uploads", []))), (0, 0)); sys.exit(0 if all(results) else 1)

c, j = req("GET", "/coven/api/bot/tools"); names = [t["name"] for t in j["tools"]]
check("no dangerous tools", any(n for n in names if any(w in n for w in ("shell", "wallet", "sign", "order", "key", "trade", "exec"))), False)

if "helpers" in MODES:
    check("tools include delegate", "delegate" in names, True)
    c, _ = req("POST", "/coven/api/bot/helpers/cancel", {"id": "x"}, use_csrf=False); check("helpers/cancel without CSRF", c, 403)
    c, j = req("POST", "/coven/api/bot/convs/new", {"mode": "chat"}); cid = j["id"]
    c, j = req("POST", "/coven/api/bot/send", {"conv": cid, "model": "gpt-oss-20b", "text":
        "Use the delegate tool now to hand this task to a background helper: 'Check models_status and engine_status and report "
        "which local models are running, the RAM headroom, and whether the Arcis engine is healthy.' Then tell me it is queued."})
    check("helper: send", c, 200); mid = j["msg"]; secs = wait_poll(mid); T["chat turn with delegate"] = secs
    m, _ = get_msg(cid, mid); tl = [e["name"] for e in m["meta"].get("tools", [])]
    check("chat called delegate", "delegate" in tl, True); print(f"      chat {m['status']} in {secs}s; tools={tl}; reply: {m['content'][:200]!r}", flush=True)
    c, j = req("GET", f"/coven/api/bot/helpers?conv={cid}"); hs = j["helpers"]; check("helper listed", len(hs) >= 1, True)
    hid = hs[-1]["id"] if hs else None; t0 = time.time(); hp = {}
    while hid and time.time() - t0 < 900:
        time.sleep(5); c, j = req("GET", f"/coven/api/bot/helpers?conv={cid}"); hp = next(x for x in j["helpers"] if x["id"] == hid)
        if hp["status"] not in ("queued", "running"): break
    T["helper run (queue->done)"] = round(time.time() - t0, 1)
    check("helper done", hp.get("status"), "done"); print(f"      helper {hid}: {hp.get('seconds')}s run, steps={[s['name'] for s in hp.get('steps', [])]}; result: {(hp.get('result') or '')[:240]!r}", flush=True)
    c, j = req("GET", f"/coven/api/bot/conv?id={cid}"); posted = [x for x in j["msgs"] if x["meta"].get("helper") == hid]
    check("helper result posted into parent conversation", len(posted), 1)
    check("helper used only allowed tools", all(s["name"] in ("models_status", "engine_status", "melos_status", "tunnel_status", "recent_logs", "research_library", "research_start", "research_status", "recall", "search_uploads", "read_upload") for s in hp.get("steps", [])), True)
    # cancel: queue a second helper through chat, cancel it at once
    c, j = req("POST", "/coven/api/bot/send", {"conv": cid, "model": "gpt-oss-20b", "text":
        "Delegate another background helper task now: 'Read the last 80 lines of the coven-research and coven-bot logs and summarize any errors.' Just confirm."})
    mid = j["msg"]; wait_poll(mid)
    c, j = req("GET", f"/coven/api/bot/helpers?conv={cid}"); act = [x for x in j["helpers"] if x["status"] in ("queued", "running")]
    if act:
        c, r = req("POST", "/coven/api/bot/helpers/cancel", {"id": act[0]["id"]}); check("helper cancel", c, 200)
        t0 = time.time()
        while time.time() - t0 < 120:
            time.sleep(3); c, j = req("GET", f"/coven/api/bot/helpers?conv={cid}"); x = next(y for y in j["helpers"] if y["id"] == act[0]["id"])
            if x["status"] not in ("queued", "running"): break
        check("helper cancelled", x["status"], "cancelled")
    else:
        check("second helper queued (for cancel test)", False, True)
    c, j = req("GET", "/coven/api/bot/audit"); acts = {a["action"] for a in j["audit"]}
    check("audit has helper.queue/start/done/cancel", {"helper.queue", "helper.start", "helper.done", "helper.cancel"} <= acts, True)

def mini_pdf(lines):
    body = "BT /F1 12 Tf 72 720 Td 16 TL " + " ".join(f"({l}) Tj T*" for l in lines) + " ET"
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            f"<< /Length {len(body)} >>\nstream\n{body}\nendstream", "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out = b"%PDF-1.4\n"; offs = []
    for i, o in enumerate(objs, 1): offs.append(len(out)); out += f"{i} 0 obj\n{o}\nendobj\n".encode()
    x = len(out); out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode() + b"".join(f"{o:010d} 00000 n \n".encode() for o in offs)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n".encode(); return out

def send_blob(kind, data, begin, part=512 * 1024):
    c, b = req("POST", f"/coven/api/bot/{kind}/begin", dict(begin, size=len(data), sha256=hashlib.sha256(data).hexdigest()))
    if c != 200: return c, b, 0
    biggest = 0
    for i in range(b["parts"]):
        body = {"id": b["id"], "idx": i, "data": base64.b64encode(data[i * part:(i + 1) * part]).decode()}
        biggest = max(biggest, len(json.dumps(body)))
        c, r = req("POST", f"/coven/api/bot/{kind}/part", body)
        if c != 200: return c, r, biggest
    c, r = req("POST", f"/coven/api/bot/{kind}/finish", {"id": b["id"]}); return c, r, biggest

def wait_upload(cid, uid, timeout=600):
    t0 = time.time()
    while time.time() - t0 < timeout:
        c, j = req("GET", f"/coven/api/bot/uploads?conv={cid}"); u = next((x for x in j["uploads"] if x["id"] == uid), None)
        if u and u["status"] != "processing": return u, round(time.time() - t0, 1)
        time.sleep(2)
    return u, round(time.time() - t0, 1)

if "uploads" in MODES:
    c, j = req("POST", "/coven/api/bot/convs/new", {"mode": "chat"}); cid = j["id"]
    c, _ = req("POST", "/coven/api/bot/uploads/begin", {"conv": cid, "name": "a.txt", "size": 5, "sha256": "0" * 64}, use_csrf=False); check("uploads/begin without CSRF", c, 403)
    c, j = req("POST", "/coven/api/bot/uploads/begin", {"conv": cid, "name": "huge.txt", "size": 11 * 1048576, "sha256": "0" * 64}); check("11 MB rejected", c, 400)
    c, j = req("POST", "/coven/api/bot/uploads/begin", {"conv": cid, "name": "reads.fastq", "size": 100, "sha256": "0" * 64}); check("FASTQ by extension rejected (415)", c, 415); print("      note:", (j or {}).get("error", "")[:120])
    c, j = req("POST", "/coven/api/bot/uploads/begin", {"conv": cid, "name": "tool.exe", "size": 100, "sha256": "0" * 64}); check(".exe rejected (415)", c, 415)
    c, j, _ = send_blob("uploads", b"hello world", {"conv": cid, "name": "bad.txt"}); 
    c, b = req("POST", "/coven/api/bot/uploads/begin", {"conv": cid, "name": "bad.txt", "size": 11, "sha256": hashlib.sha256(b"other bytes").hexdigest()})
    req("POST", "/coven/api/bot/uploads/part", {"id": b["id"], "idx": 0, "data": base64.b64encode(b"hello world").decode()})
    c, j = req("POST", "/coven/api/bot/uploads/finish", {"id": b["id"]}); check("checksum mismatch rejected", c, 400)
    fasta = (">seq1 test\n" + "ACGTACGTTAGCCGATAGCTAGCTAGGCTAGCTAGCATCGATCGA\n" * 30).encode()
    c, j, _ = send_blob("uploads", fasta, {"conv": cid, "name": "looks-innocent.txt"}); u, _ = wait_upload(cid, j["id"])
    check("FASTA content in a .txt rejected after sniffing", u["status"], "rejected")
    notes = ("# Plum Heron project notes\n\nThe project codename for the winter build is AMBER-KESTREL-7.\n"
             "The staging server lives in rack C4 and the release window is the second Tuesday of each month.\n"
             "Coffee order for the team: two oat flat whites.\n").encode()
    t0 = time.time(); c, j, _ = send_blob("uploads", notes, {"conv": cid, "name": "plum-heron-notes.md"}); check("md upload", c, 200)
    u, secs = wait_upload(cid, j["id"]); T["md upload+index"] = round(time.time() - t0, 1); check("md ready + embedded", (u["status"], u["embedded"] == u["chunks"]), ("ready", True))
    pdf = mini_pdf(["Quarterly sensor report", "Average tank temperature was 18.4 C in October.", "Fermenter F3 needs a new gasket."])
    t0 = time.time(); c, j, _ = send_blob("uploads", pdf, {"conv": cid, "name": "sensor-report.pdf"}); check("pdf upload", c, 200)
    u, secs = wait_upload(cid, j["id"]); T["pdf upload+index"] = round(time.time() - t0, 1); check("pdf ready (pdftotext)", u["status"], "ready"); print(f"      pdf: {u['chars']} chars, {u['chunks']} chunk(s)")
    rows = "\n".join(f"{i},batch-{i:06d},{(i * 37) % 1000 / 10:.1f},ok,some free text describing lot {i} with extra padding for size" for i in range(26000))
    big = ("id,batch,gravity,status,comment\n" + rows).encode()
    t0 = time.time(); c, j, biggest = send_blob("uploads", big, {"conv": cid, "name": "batches.csv"}); T["csv upload (%.1f MB)" % (len(big) / 1048576)] = round(time.time() - t0, 1)
    check(f"multi-part csv upload ({len(big)} bytes, {(len(big) + 524287) // 524288} parts)", c, 200); check("largest request body < 1,000,000 bytes", biggest < 1000000, True); print("      largest part request:", biggest, "bytes")
    t0 = time.time(); u, secs = wait_upload(cid, j["id"], 1800); T["csv index"] = round(time.time() - t0, 1); check("csv ready", u["status"], "ready")
    check("csv: first chunks embedded, rest keyword", (u["embedded"] or 0) > 0, True); print(f"      csv: {u['chars']} chars, {u['chunks']} chunks, {u['embedded']} embedded; note: {u['note']}")
    c, j = req("POST", "/coven/api/bot/send", {"conv": cid, "model": "gpt-oss-20b", "text": "According to my attached notes file, what is the project codename for the winter build, and which fermenter needs a gasket per the PDF?"})
    mid = j["msg"]; secs = wait_poll(mid); T["chat over uploads"] = secs; m, _ = get_msg(cid, mid)
    tl = [e["name"] for e in m["meta"].get("tools", [])]; print(f"      chat {m['status']} in {secs}s; tools={tl}; reply: {m['content'][:260]!r}", flush=True)
    check("model used upload tools", any(n in ("search_uploads", "read_upload") for n in tl), True)
    norm = re.sub("[\u2010-\u2015\u2212]", "-", m["content"]).replace("\u202f", " ").replace("\u00a0", " ")
    check("answer has codename + fermenter", ("AMBER-KESTREL-7" in norm, "F3" in norm), (True, True))
    c, j = req("GET", f"/coven/api/bot/uploads?conv={cid}"); keep = [u for u in j["uploads"] if u["name"] == "batches.csv"]
    c, _ = req("POST", "/coven/api/bot/uploads/delete", {"id": keep[0]["id"]}); check("upload delete", c, 200)
    c, j = req("GET", f"/coven/api/bot/uploads?conv={cid}"); check("deleted upload gone", any(u["name"] == "batches.csv" for u in j["uploads"]), False)
    c, j = req("GET", "/coven/api/bot/audit"); acts = {a["action"] for a in j["audit"]}
    check("audit has upload.add/ready/reject/delete", {"upload.add", "upload.ready", "upload.reject", "upload.delete"} <= acts, True)

if "voice" in MODES:
    c, v = req("GET", "/coven/api/bot/voice"); check("voice available", v.get("available"), True); print(f"      whisper memory: {v.get('memory_mb')} MB")
    c, _ = req("POST", "/coven/api/bot/voice/begin", {"size": 10, "sha256": "0" * 64}, use_csrf=False); check("voice/begin without CSRF", c, 403)
    c, j, _ = send_blob("voice", b"not a wav file at all", {}); check("non-WAV rejected", c, 400)
    wav = open(os.environ.get("VOICE_WAV", "/opt/llama/whisper.cpp/samples/jfk.wav"), "rb").read()
    t0 = time.time(); c, j, _ = send_blob("voice", wav, {}); check("voice upload", c, 200); r = {}
    while time.time() - t0 < 240:
        time.sleep(1); c, r = req("GET", f"/coven/api/bot/voice/result?id={j['id']}")
        if r.get("status") != "transcribing": break
    T["voice round trip (%.0f KB)" % (len(wav) / 1024)] = round(time.time() - t0, 1)
    check("transcribed", r.get("status"), "done"); print(f"      whisper {r.get('seconds')}s for {r.get('audio_seconds')}s audio: {r.get('text', '')[:200]!r}")
    check("transcript content", "country" in (r.get("text") or "").lower(), True)

# ---- summary
print("timings:", json.dumps(T), flush=True)
print(f"{sum(results)}/{len(results)} passed"); sys.exit(0 if all(results) else 1)
