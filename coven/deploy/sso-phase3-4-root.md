# SSO phases 3-4: steps that need root (prepared, NOT run by the bot)

## A. New VPS (NEW_VPS): Melos engine with coven SSO
    cd /opt/arcis/engine/bin
    sha256sum arcis arcis.bak-pre-coven-sso-20261119T183402Z arcis.coven-sso   # 6912782f.., 6912782f.., dc8c1a4d..
    curl -s http://127.0.0.1:8080/api/melos/pedals                              # pending pedals are lost on restart
    install -m 755 arcis.coven-sso arcis.new && mv arcis.new arcis              # goji-owned file; no root needed
    sudo systemctl restart arcis-engine && systemctl show -p MainPID arcis-engine
    python3 /path/to/coven/tests/e2e_melos_sso.py http://127.0.0.1:8080         # stateless checks only (no pedals)
  Rollback:
    install -m 755 /opt/arcis/engine/bin/arcis.bak-pre-coven-sso-20261119T183402Z /opt/arcis/engine/bin/arcis.new \
      && mv /opt/arcis/engine/bin/arcis.new /opt/arcis/engine/bin/arcis && sudo systemctl restart arcis-engine

## B. New VPS: coven login return-to (static files only, no coven restart; static() reads files per request)
    sudo tar czf /opt/coven-backups/www-pre-sso4-$(date -u +%Y%m%dT%H%M%SZ).tgz -C /opt/coven www
    sudo install -o root -g root -m 644 /home/goji/coven-www-sso4/app.js /home/goji/coven-www-sso4/index.html /opt/coven/www/
    sha256sum /opt/coven/www/app.js /opt/coven/www/index.html                    # 25878b3c.., a34cf4ce..
  Rollback:
    sudo tar xzf /opt/coven-backups/www-pre-sso4-<TS>.tgz -C /opt/coven
    (or the phase-1 state: /opt/coven-backups/www-pre-sso-20261119T182035.tgz is pre-SSO, do NOT use it for this)

## C. Old VPS (OLD_VPS): Caddy proposed11 (members-only gate + return-to + analyze). Do A first, then B.
    sudo cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.bak-pre11-$(date +%s)
    sudo cp /opt/arcis/engine/Caddyfile.proposed11 /etc/caddy/Caddyfile
    sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile && sudo systemctl reload caddy
  Rollback to proposed10 (gate, no return-to, no analyze) or proposed9 (today's live, all public):
    sudo cp /opt/arcis/engine/Caddyfile.proposed10 /etc/caddy/Caddyfile   # or .proposed9
    sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile && sudo systemctl reload caddy
  Note: proposed11 includes the proposed10 members-only gate. Applying it makes the house pages members-only.

Without C, members can already generate (the route is proxied in today's Caddyfile) once A is live; analyze needs C.
Without B, "Sign in" links still land on the coven console; they just don't return to the page afterwards.
