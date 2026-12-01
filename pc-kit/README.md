# Arcis PC kit: local models, hearth, and the PC<->VPS link (Windows, 32 GB RAM)

The PC runs Arcis on local models first. The VPS (NEW_VPS) is the online fallback, reached over one SSH tunnel.
Every listener is bound to 127.0.0.1, and the only port that faces the internet is the VPS's existing SSH :22.
The setup is paper only: no wallets, keys, or exchange accounts are involved.

```
PC (all 127.0.0.1)                                           VPS (all 127.0.0.1)
 arcis.exe :9090 ──/infer──► llama-server :8096 (qwen3-4b)    arcis-engine :8080 (/v1)
            └─ fallback ──► :18080 ═══ ssh -L (arcispc) ═══► :8080
 arcis-botd :8130 ─► :8096 first, then :18080                 arcis-botd :8130 (primary hearth, routines, desk)
 (hearth copy)        :18130 ═══════ ssh -L ═══════════════► :8130
 embeddings :8110   plus/max model :8081 (optional)
```

Failover: local llama-server, then the VPS engine through the tunnel, then the built-in library (arcis.exe only).
If the tunnel is down, the PC still works offline. If the PC model is down, the PC still works online.

## Layout
| Path | What |
|---|---|
| `scripts\*.ps1` | Run them in order from `scripts\` in Windows PowerShell 5.1 (`powershell -ExecutionPolicy Bypass -File …`) |
| `bin\arcis-local1.exe` | arcis.exe v0.7.0 with real local models added to `/infer` (patches in `patches\arcis-windows-local1\`) |
| `bin\arcis-botd.exe` | The Arcis Bot daemon from the VPS, as a Windows build (arcis-bot commit 2cce262) |
| `bin\SHA256SUMS` | Hashes the scripts check before using any binary |
| `manifest\models.json` | Pinned URLs and the sha256 and size of every model and llama.cpp build |
| `vps\add-pc-access.sh` | VPS-side restricted `arcispc` account. Prepared but **not applied** |
| `patches\` | Source changes, for review |

Files go to `%LOCALAPPDATA%\Arcis\{bin,llm,llama,run,logs}` (kit-owned) and `%APPDATA%\Arcis\hearth` (hearth).
House and photo files go to `%APPDATA%\Arcis\models` (the same place arcis.exe pulls them to).

## 0. Prerequisites (about 5 min)
- Windows 10/11 x64, 32 GB RAM, **at least 25 GB free** (core only: 6 GB).
- Built into Windows: `curl.exe`, `tar.exe`, OpenSSH client (`ssh.exe`, `sftp.exe`).
  - If `ssh` is missing, add it under Settings > Apps > Optional features > OpenSSH Client.
- **Git for Windows**, for `openssl.exe`, which decrypts the hearth.
- A new PC key, created on the PC: `ssh-keygen -t ed25519 -f $env:USERPROFILE\.ssh\arcis_pc_ed25519 -C arcis-pc`
  - Give it an empty passphrase so the autostart tunnel can use it. The key can only forward ports 8080/8130 and read the outbox, which limits the risk.
  - Send the contents of `arcis_pc_ed25519.pub` (public only) to the VPS step below.
- On the VPS (admin, needs your approval): `sudo bash vps/add-pc-access.sh --pubkey '<that .pub line>' [--with-models]`
  - The script runs `sshd -t` before `reload`, so open sessions are not dropped.
  - It does not touch `arcistunnel`.
  - Rollback: `--rollback`.
- First connection pins the host key: `ssh -i $env:USERPROFILE\.ssh\arcis_pc_ed25519 arcispc@NEW_VPS`
  - Check the fingerprint against `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` on the VPS, then answer yes.
  - You land in sftp. Type `bye`.
- Get the kit: `sftp -i …arcis_pc_ed25519 arcispc@NEW_VPS`, then `get arcis-pc-kit.zip` and `get arcis-pc-kit.zip.sha256`.
  - Check it with `(Get-FileHash arcis-pc-kit.zip).Hash` and compare against the .sha256 file.
  - Unzip to e.g. `C:\Arcis\arcis-pc-kit`.
- Run `.\00-prereqs.ps1` (read-only). Everything should print OK or a clear next action.
- **Verify:** all prereq lines OK. **Rollback:** nothing to undo.

## 1. Local models (ITEM-2), about 15–60 min (downloads)
Model choices for 32 GB RAM with a slow or unknown GPU (CPU inference by default):

| Set | Model | Disk | RAM | Role |
|---|---|---|---|---|
| core (required) | Qwen3-4B-Instruct-2507 Q4_K_M | 2.5 GB | ~4 GB | Main chat on :8096, roughly 8–15 tok/s on a modern 8-core CPU |
| core | Qwen3-Embedding-0.6B Q8_0 | 0.6 GB | ~1 GB | Embeddings on :8110 |
| plus | gpt-oss-20b MXFP4 | 12.1 GB | ~14–16 GB | Stronger reasoning on :8081 (MoE, so usable on CPU) |
| max (pick ≤1) | Qwen3-30B-A3B-Instruct-2507 UD-Q4_K_XL | 17.7 GB | ~20–21 GB | Best quality that fits. Tight: close other big apps |
| max | Qwen3.5-9B Q4_K_M | 5.7 GB | ~7 GB | Dense middle option |
| house | R1-Distill-1.5B, Llama-3.2-1B | 1.9 GB | – | Pre-stages arcis.exe's own house files so it never pulls from HF |
| photo | flux-2-klein-4b + vae + Qwen3-4B | 5.4 GB | – | Only if you use arcis photo mode |

Every file is fetched from a pinned URL and checked against the manifest's sha256. A mismatch renames the file to `*.BADSHA` and stops the script.

```powershell
cd C:\Arcis\arcis-pc-kit\scripts
.\10-get-llama.ps1 -Build cpu              # or -Build vulkan (any GPU) / -Build cuda (NVIDIA), llama.cpp b12676
.\20-get-models.ps1 -Sets core,house       # add ,plus or ,max as decided; -Source vps uses the VPS outbox copy (needs --with-models)
.\30-start-llm.ps1                         # core; -Plus adds gpt-oss-20b; -Max qwen3-30b-a3b-instruct; -Gpu if a GPU build
.\60-arcis.ps1 -Exe local1                 # or -Exe stock -StockPath <your arcis.exe>
```

- llama-server flags: `--host 127.0.0.1 -np 1 --jinja -c 8192` (gpt-oss: `-c 16384`), `-t` = physical cores, and `--alias` set to the model id. Embeddings use `--embedding`.
- `60-arcis.ps1` sets the following:
  - `ARCIS_LLM_URL=http://127.0.0.1:8096`
  - `ARCIS_LLM_FALLBACK=http://127.0.0.1:18080`
  - `ARCIS_LLM_MODEL=qwen3-4b-instruct`
  - `ARCIS_NO_PULL=1`
- Stock v0.7.0 ignores these variables. Its chat is the built-in library only, so real local models need `local1`.
- **Verify:** `.\70-verify.ps1` shows PASS for llama build, chat health, chat answers, embedding, and arcis.exe health mode = `local-llm`.
- **Rollback:**
  - `.\30-start-llm.ps1 -Stop` and `.\60-arcis.ps1 -Stop` (exact PIDs only).
  - `.\90-rollback.ps1 -RemoveModels -RemoveLlama -RemoveBin` deletes the downloads.
  - Your original arcis.exe and `%APPDATA%\Arcis` stay untouched. To go back, just run the stock exe again.

## 2. Hearth import, about 5 min
- An encrypted export already exists on the VPS: `/home/goji/arcis-pc-kit/hearth-20261124.arcis-hearth`.
  - sha256 `a0923267…3fc84`, in SHA256SUMS. Already import-tested.
  - AES-256-CBC, PBKDF2 at 200k iterations.
- The passphrase is in `hearth.pass` (mode 600). It was never printed or sent in chat.
- `add-pc-access.sh` copies both into the outbox, readable only by `arcispc`. Your PC fetches them over the SSH key and nothing else.
- For a fresh export later, on the VPS: `sudo -u arcis-bot /opt/arcis-bot/bin/arcis-hearth export …`, then re-run the outbox copy.
```powershell
.\50-import-hearth.ps1        # sftp fetch, sha256 check, decrypt (openssl), unpack into an EMPTY %APPDATA%\Arcis\hearth
.\40-tunnel.ps1               # step 3, needed for botd's online fallback
.\55-start-botd.ps1           # arcis-botd on 127.0.0.1:8130 with the hearth copy; routines OFF (VPS runs them)
Remove-Item $env:LOCALAPPDATA\Arcis\inbox\hearth.pass   # after import
```
- **The VPS stays primary.** It owns routines, the desk digest, and coven.
- The PC copy serves chat, memory, and inbox offline. `-Routines` lets the PC run routines too, which means a routine can run twice.
- PC-side edits do not sync back yet.
- **Verify:** "hearth present", "PC arcis-botd health/chat" PASS. `curl.exe http://127.0.0.1:8130/memory` lists the VPS facts.
- **Rollback:**
  - `.\55-start-botd.ps1 -Stop`
  - `.\90-rollback.ps1 -RestoreHearth` moves the hearth aside to `hearth.rollback-<time>` and deletes nothing.
  - The VPS hearth is never modified by any of this.
  - On the VPS: `sudo rm /srv/arcispc/outbox/hearth.pass` once imported.

## 2b. Two-way hearth sync (Track B, optional), about 2 min to set up
- **VPS (once, as goji):** re-run the access script with `--with-sync` (adds a write-only drop folder `/srv/arcispc/inbox`; the outbox stays read-only):
  `sudo bash add-pc-access.sh --pubkey '<your PC key line>' --with-sync`.
  Then set the sync base to the bundle you imported: `sudo /opt/arcis-kb/bin/arcis-hearth-sync init-base --from /home/goji/arcis-pc-kit/hearth-20261124.arcis-hearth`.
- **PC:** keep the passphrase for sync instead of deleting it: `Move-Item $env:LOCALAPPDATA\Arcis\inbox\hearth.pass $env:LOCALAPPDATA\Arcis\run\hearth.pass` (the import step already locked its ACL to you).
- **Run:** `.\56-sync-hearth.ps1` (or `-DryRun`). It stops the PC botd for about 30 s, uploads the encrypted PC hearth, the VPS merges it (`arcis-hearth-sync.path`), and the merged hearth is swapped in. The old PC copy stays as `%APPDATA%\Arcis\hearth.pre-sync-<time>` (newest 3).
- **Rules (VPS is primary):** facts added on either side are kept; a fact deleted on either side is deleted; the same fact id with different text keeps the VPS text; a chat that diverged keeps the VPS copy and the PC copy is saved beside it as `<chat>.pc-conflict-<time>.json`; member chats (`m-*`) never leave the VPS; routines, routine state, confirms and the paper desk come only from the VPS.
- **Before every merge** the VPS takes an encrypted snapshot (`/var/backups/arcis-hearth`, newest 8; also every 6 h). Undo on the VPS: `sudo systemctl stop arcis-bot`, import a snapshot into an empty dir with `arcis-hearth import`, swap, start.
- **Verify:** the script prints the merge report; `curl.exe http://127.0.0.1:8130/memory` on the PC and `curl -s 127.0.0.1:8130/memory` on the VPS list the same facts.

## 3. PC<->VPS tunnel, about 2 min
```powershell
.\40-tunnel.ps1               # hidden auto-reconnect loop; ssh -N with ExitOnForwardFailure, keepalive 30 s
```
- Equivalent command: `ssh -N -L 127.0.0.1:18080:127.0.0.1:8080 -L 127.0.0.1:18130:127.0.0.1:8130 -i …arcis_pc_ed25519 arcispc@NEW_VPS`
- Both ends are loopback. sshd `PermitOpen` and the key's `permitopen=` allow only those two targets.
- There are no remote forwards and no shell, and no new public ports.
- **Verify:** "tunnel: VPS engine via :18080" and "tunnel: VPS arcis-botd via :18130" PASS. "listeners are loopback-only" PASS.
- Failover drill:
  1. Run `.\30-start-llm.ps1 -Stop`, then `.\70-verify.ps1`. arcis mode should be `vps-llm` and botd chat should still answer.
  2. Restart with `.\30-start-llm.ps1`.
- **Rollback:**
  - `.\40-tunnel.ps1 -Stop` (loop PID plus ssh PID).
  - On the VPS: `sudo bash add-pc-access.sh --rollback` removes the sshd drop-in (backed up), removes the user, and moves `/srv/arcispc` aside.

## 4. Optional autostart, about 1 min
- `.\80-autostart.ps1 [-Plus]` creates per-user logon tasks: Arcis-LLM, Arcis-Tunnel, Arcis-Botd. Each is staggered by 30 s.
- No admin rights, services, or firewall rules are needed.
- **Rollback:** `.\80-autostart.ps1 -Remove`.

## 3b. VPS mirror, failover and encrypted backups (Track F), about 10 min
- **Mirror.** `10-get-llama.ps1`, `15-get-tools.ps1` and `20-get-models.ps1` take `-Source auto|mirror|public` (default `auto`). In auto mode they pull from the VPS mirror over the existing SSH key (sftp, resumable, sha256-checked against `manifest/models.json`) and fall back to Hugging Face or GitHub when the mirror is unreachable. The mirror has no public port.
- **Failover.** `55-start-botd.ps1` starts arcis-botd with `ARCIS_ENGINE_LABEL=pc`, `ARCIS_ENGINE_FALLBACK_LABEL=vps` and `ARCIS_ENGINE_MAX_INFLIGHT=2`. When the local model is busy or down, the reply comes from the VPS, and when neither is reachable it comes from the library. Each reply carries `answered_by`, and `70-verify.ps1` checks it.
- **Backups.** The VPS writes an encrypted nightly bundle (02:40 ET) to its outbox. `.\85-pull-backups.ps1` pulls new bundles, verifies their sha256 and keeps the newest 14. `-TestDecrypt` does a test restore, and `-Register` sets up a daily pull task (`-Unregister` removes it).
- **One-time owner step.** On the VPS, run `sudo bash vps/add-pc-access.sh <pc-pubkey>`. It gives the PC key read access to the mirror and backups, and by default makes the PC's age key the backup recipient. To keep the passphrase mode instead, pass `--no-backup-key`. To undo it, run `--rollback`.
- `bin/arcis-botd.exe` is built from `track-b-install` (Tracks A, B, E and F) for `x86_64-windows-gnu`, cpu baseline.

## Full verification checklist (`.\70-verify.ps1`)
llama build · chat :8096 health · chat answers · embedding :8110 · plus/max :8081 (optional) · tunnel :18080 · tunnel :18130 paper_only · loopback-only listeners · hearth present · botd :8130 health · botd chat · arcis.exe :9090 · arcis.exe mode local-llm/vps-llm.
After that, run the manual failover drill above.

## Full rollback
- `.\90-rollback.ps1` removes the autostart tasks and stops every kit process by exact PID. Files are kept.
- Add `-RemoveModels -RemoveLlama -RemoveBin -RestoreHearth` to remove everything the kit added.
- On the VPS: `sudo bash add-pc-access.sh --rollback`.

## Decisions for the owner
1. **arcis.exe:** `local1` (real local models, built from v0.7.0 plus 2 patches, built on Linux, untested on Windows) or stock (library chat only).
2. **Model sets:** core only, core+plus (gpt-oss-20b), or core+max (Qwen3-30B-A3B is tight on 32 GB; Qwen3.5-9B is safer). Plus or max, not both at once.
3. **llama build:** cpu (safe default), vulkan, or cuda. This depends on the GPU, which `00-prereqs` reports.
4. **VPS access:** approve running `add-pc-access.sh` with your PC public key. Also decide whether to use `--with-models` (download from the VPS instead of HF) and whether to keep the key passphrase-less for autostart.
5. **Hearth:** confirm the VPS stays primary with PC routines off. Exclude member `m-*` sessions from the export? (Likely none now; a re-export can drop them.)
6. **House/photo pre-stage** and **autostart:** yes or no.

## Time tonight
- Prereqs plus VPS access: about 10 min.
- Downloads: core+house ≈ 4.4 GB, 5–15 min. plus adds 12 GB (15–40 min). max adds 6–18 GB.
- Start and verify: about 10 min. Hearth: 5 min.
- **Total ≈ 30–45 min core only, 60–90 min with plus or max.**
