#!/bin/sh
# Coven account CLI, run as goji on the new VPS (uses goji's sudo to act as the coven user).
#   /opt/coven/coven-admin.sh list
#   /opt/coven/coven-admin.sh reset-password fivemil_   # new password -> /etc/arcis/secrets/admin-initial.txt (600), forced change
#   /opt/coven/coven-admin.sh reset-totp fivemil_       # clear authenticator; code no longer required unless enrollment is required
#   /opt/coven/coven-admin.sh add-test test_xxx [member] # throwaway account; initial password in secrets/test_xxx-initial.txt (600)
#   /opt/coven/coven-admin.sh delete test_xxx         # remove an account (e.g. throwaway e2e accounts)
# Member center parity (members only; admin accounts are refused). Generated passwords are printed ONCE on
# stdout and never stored in plaintext; the member must change it at first sign-in:
#   /opt/coven/coven-admin.sh member-add <user> ["Display name"] [--require-totp]
#   /opt/coven/coven-admin.sh member-edit <user> enable|disable|require-totp|optional-totp|display "<text>"
#   /opt/coven/coven-admin.sh member-reset-password <user>
#   /opt/coven/coven-admin.sh member-reset-totp <user>
#   /opt/coven/coven-admin.sh member-delete <user>     # also deletes the member's Arcis bot data
# Passwords for admin/test accounts are never printed. Read the file with:  sudo cat /etc/arcis/secrets/admin-initial.txt
set -eu
case "${1:-}" in
  list|reset-password|reset-totp|delete|add-test|member-add|member-edit|member-reset-password|member-reset-totp|member-delete) ;;
  *) echo "usage: $0 list | reset-password <user> | reset-totp <user> | delete <user> | add-test <test_user> [member] | member-add <user> [display] [--require-totp] | member-edit <user> <what> | member-reset-password <user> | member-reset-totp <user> | member-delete <user>" >&2; exit 2 ;;
esac
if [ "$1" = delete ] || [ "$1" = add-test ]; then case "${2:-}" in test_*) ;; *) echo "$1: only test_ accounts" >&2; exit 2 ;; esac; fi
exec sudo -u coven env COVEN_ROOT=/opt/coven /opt/coven/bin/coven "$@"
