#!/bin/sh
# /opt/coven/bin/coven-pull.sh on the NEW VPS, run as coven by coven-pull.service (timer: every 15 min).
# Pulls the paper-only snapshot from the old VPS through a forced-command key, then builds
# summary.json + manifest.txt for the console. Read only on both ends.
set -eu
R=/opt/coven
S=$R/secrets
D=$R/state
mkdir -p "$D"
T=$(mktemp -d "$D/.pull.XXXXXX")
trap 'rm -rf "$T"' EXIT
/usr/bin/ssh -n -i "$S/oldvps_ro" -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=15 \
  -o UserKnownHostsFile="$S/oldvps_known_hosts" -o StrictHostKeyChecking=yes -o HostKeyAlgorithms=ssh-ed25519 \
  goji@OLD_VPS export > "$T/snap.tgz"
mkdir -p "$T/raw" "$T/out/files"
tar -xzf "$T/snap.tgz" -C "$T/raw" --no-same-owner --no-same-permissions
/usr/bin/python3 - "$T/raw" "$T/out" <<'PY'
import csv, json, os, re, sys, time
raw, out = sys.argv[1], sys.argv[2]
names = []
for dp, _, fs in os.walk(raw):
    for f in fs:
        src = os.path.join(dp, f)
        rel = os.path.relpath(src, raw)
        flat = re.sub(r'[^A-Za-z0-9_.-]', '_', rel.replace('/', '__'))
        if flat.startswith(('x__',)): flat = flat[3:]
        os.replace(src, os.path.join(out, 'files', flat))
        names.append(flat)
names.sort()
def scal(d):
    o = {}
    for k, v in d.items():
        if isinstance(v, (int, float, str, bool)) or v is None:
            if isinstance(v, str) and len(v) > 80: continue
            o[k] = v
        if len(o) >= 14: break
    return o
def equity(path):
    try:
        with open(path) as fh:
            rows = list(csv.DictReader(fh))
        col = 'usd_total' if rows and 'usd_total' in rows[0] else (list(rows[0].keys())[1] if rows else None)
        vals = [float(r[col]) for r in rows[-240:] if r.get(col) not in (None, '')]
        return vals, (rows[-1].get('bar_utc') if rows else None)
    except Exception:
        return [], None
strats = []
fdir = os.path.join(out, 'files')
for n in names:
    if not n.endswith('.json') or n.startswith('rugdesk'): continue
    if 'closed' in n or 'pre-opt' in n: continue
    try:
        d = json.load(open(os.path.join(fdir, n)))
    except Exception:
        continue
    if not isinstance(d, dict): continue
    name = d.get('ledger') or d.get('name') or n.rsplit('.', 1)[0]
    f = scal(d)
    if isinstance(d.get('h'), dict): f['holdings'] = {k: round(v, 6) if isinstance(v, float) else v for k, v in d['h'].items()}
    base = n[:-5]
    eq, last_bar = equity(os.path.join(fdir, base + '.equity.csv'))
    if eq:
        f['last_equity_usd'] = round(eq[-1], 4)
        f['last_bar_utc'] = last_bar
    strats.append({'name': name, 'file': n, 'fields': f, 'equity': eq})
exported = open(os.path.join(fdir, 'exported_utc.txt')).read().strip() if 'exported_utc.txt' in names else None
json.dump({'snapshot': exported or time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'strategies': strats, 'files': names, 'paper_only': True}, open(os.path.join(out, 'summary.json'), 'w'))
open(os.path.join(out, 'manifest.txt'), 'w').write('\n'.join(names) + '\n')
PY
cp "$T/out/files/tunnel.log" "$T/out/tunnel.log" 2>/dev/null || true
rm -rf "$D/oldvps.old"
[ -d "$D/oldvps" ] && mv "$D/oldvps" "$D/oldvps.old"
mv "$T/out" "$D/oldvps"
rm -rf "$D/oldvps.old"
echo "pulled $(wc -l < "$D/oldvps/manifest.txt") files"
