# Member home + Trading hub: steps that need root (prepared, NOT run by the bot)

Live today is Caddyfile.proposed11. This ships a members-only home at /home/ and a
Trading hub at /trading/, plus a shared nav. Existing trading URLs still serve.
Nothing below restarts coven (a restart would sign everyone out).

Order: apply Caddy proposed13 first, then publish the site files, so /home/ and
/trading/ are never briefly public. This is the single root Caddy step (it includes
the earlier proposed12 /home/ gate).

## C. Old VPS: Caddy proposed13 (you run this; no root on this host)

    sudo cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.bak-pre13-$(date +%s)
    sudo cp /opt/arcis/engine/Caddyfile.proposed13 /etc/caddy/Caddyfile
    sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile && sudo systemctl reload caddy

Rollback to proposed11 (today's live gate, no /home/ or /trading/ membership check):

    sudo cp /opt/arcis/engine/Caddyfile.proposed11 /etc/caddy/Caddyfile
    sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile && sudo systemctl reload caddy

## D. Old VPS: site files (goji, no root). Run after C.

Staged at /home/goji/site-home1/. Backups go to /opt/arcis/community/site-backups/*bak-pre-home1-<TS>*.

    bash /home/goji/site-home1/install-home.sh /home/goji/site-home1

This copies chrome, home, and trading assets, writes /var/www/arcis/home/ and /trading/,
bumps chrome tags to ?v=trade1, and injects the chrome into house pages.

## B. New VPS: coven www (static files only, no coven restart)

Staged at /home/goji/coven-www-home1/ (app.js, index.html).

    sudo tar czf /opt/coven-backups/www-pre-home1-$(date -u +%Y%m%dT%H%M%SZ).tgz -C /opt/coven www
    sudo install -o root -g root -m 644 /home/goji/coven-www-home1/app.js /home/goji/coven-www-home1/index.html /opt/coven/www/

Rollback:

    sudo tar xzf /opt/coven-backups/www-pre-home1-<TS>.tgz -C /opt/coven
