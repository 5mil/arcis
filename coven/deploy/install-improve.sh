#!/bin/bash
# install-improve.sh — one-time new-VPS setup for the coven-improve sandbox.
# Run as goji with sudo. Idempotent. Does not restart coven, does not install live www,
# does not write an approval token, does not add remotes or credentials.
set -euo pipefail
if [ "$(id -u)" -ne 0 ]; then
  echo "run as root (sudo bash $0 /path/to/coven.bundle)" >&2
  exit 1
fi
BUNDLE="${1-}"
if [ ! -f "$BUNDLE" ]; then
  echo "usage: sudo bash $0 /path/to/coven.bundle" >&2
  exit 2
fi

HOME_DIR=/var/lib/coven-improve
if ! getent passwd coven-improve >/dev/null; then
  useradd --system --home-dir "$HOME_DIR" --create-home --shell /bin/bash \
    --comment 'coven sandbox coder' coven-improve
fi
passwd -l coven-improve >/dev/null
# no login group shared with coven
# Compare group names exactly. grep -w would also match the word
# "coven" inside the group name "coven-improve".
if id -nG coven-improve | tr ' ' '\n' | grep -qx coven; then
  echo "refusing: coven-improve must not be in group coven" >&2
  exit 3
fi
install -d -o coven-improve -g coven-improve -m 750 "$HOME_DIR"
install -d -o coven-improve -g coven-improve -m 750 "$HOME_DIR/stage" "$HOME_DIR/stage/www" "$HOME_DIR/root"
# no SSH keys
rm -rf "$HOME_DIR/.ssh"
install -d -o coven-improve -g coven-improve -m 700 "$HOME_DIR/.ssh"
# no github / gh creds
rm -f "$HOME_DIR/.git-credentials" "$HOME_DIR/.config/gh/hosts.yml" 2>/dev/null || true

# git clone from the bundle (local only)
if [ ! -d "$HOME_DIR/coven/.git" ]; then
  sudo -u coven-improve git clone "$BUNDLE" "$HOME_DIR/coven"
else
  # refresh from the new bundle into a tmp clone? keep existing; fetch from bundle
  sudo -u coven-improve git -C "$HOME_DIR/coven" fetch --update-head-ok "$BUNDLE" 'refs/heads/*:refs/heads/*' || true
fi
sudo -u coven-improve git -C "$HOME_DIR/coven" checkout wip-workbenches
# drop remotes
for r in $(sudo -u coven-improve git -C "$HOME_DIR/coven" remote); do
  sudo -u coven-improve git -C "$HOME_DIR/coven" remote remove "$r"
done
sudo -u coven-improve git -C "$HOME_DIR/coven" config --local core.sshCommand /bin/false
sudo -u coven-improve git -C "$HOME_DIR/coven" config --local commit.gpgsign false
HOOK="$HOME_DIR/coven/.git/hooks/pre-push"
cat > "$HOOK" << 'HOOK'
#!/bin/sh
echo "coven-improve: git push is disabled on this worktree (no remotes, no GitHub)." >&2
exit 1
HOOK
chown coven-improve:coven-improve "$HOOK"
chmod 755 "$HOOK"

# promote script: root-owned, not writable by the sandbox user
install -o root -g root -m 755 /tmp/coven-promote.sh /opt/coven/bin/coven-promote.sh
# if the worktree has the script, prefer that copy once checkout exists
if [ -f "$HOME_DIR/coven/deploy/coven-promote.sh" ]; then
  install -o root -g root -m 755 "$HOME_DIR/coven/deploy/coven-promote.sh" /opt/coven/bin/coven-promote.sh
fi

# sudoers
install -o root -g root -m 440 /tmp/sudoers-coven-improve /etc/sudoers.d/coven-improve
if [ -f "$HOME_DIR/coven/deploy/sudoers-coven-improve" ]; then
  install -o root -g root -m 440 "$HOME_DIR/coven/deploy/sudoers-coven-improve" /etc/sudoers.d/coven-improve
fi
visudo -c -f /etc/sudoers.d/coven-improve
visudo -c

# handoff copy
install -d -o root -g root -m 755 /opt/coven/handoff
if [ -f "$HOME_DIR/coven/HANDOFF.md" ]; then
  install -o root -g root -m 644 "$HOME_DIR/coven/HANDOFF.md" /opt/coven/handoff/HANDOFF.md
fi

# sandbox hint
cat > "$HOME_DIR/root/README" << 'R'
Sandbox COVEN_ROOT for coven-improve.
Listen only on 127.0.0.1:8170, e.g.:
  COVEN_ROOT=/var/lib/coven-improve/root /var/lib/coven-improve/coven/zig-out/bin/coven serve
Never point this at production users.db or /opt/coven/secrets. Never bind :8070 or :8080.
R
chown coven-improve:coven-improve "$HOME_DIR/root/README"
chmod 644 "$HOME_DIR/root/README"

# harden home: no secret files
umask 027
# goji can inspect
# report
echo "user: $(id coven-improve)"
echo "repo: $(sudo -u coven-improve git -C "$HOME_DIR/coven" log -1 --oneline)"
echo "branch: $(sudo -u coven-improve git -C "$HOME_DIR/coven" branch --show-current)"
echo "remotes: [$(sudo -u coven-improve git -C "$HOME_DIR/coven" remote)]"
echo "promote: $(ls -l /opt/coven/bin/coven-promote.sh)"
echo "sudoers: $(ls -l /etc/sudoers.d/coven-improve)"
echo "handoff: $(ls -l /opt/coven/handoff/HANDOFF.md)"
echo "token file present? $(test -e /etc/arcis/secrets/improve-approve && echo YES || echo no)"
