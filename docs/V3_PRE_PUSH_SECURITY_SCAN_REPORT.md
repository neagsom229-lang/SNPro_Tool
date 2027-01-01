# V3 Pre-Push Security Scan Report

## Scope
- Working tree proposed files (137 modified/untracked in manifest) scanned by manual pattern check.
- Git history scanned by gitleaks.

## Tools
- Gitleaks `detect --source . --redact` (v8.x, local) — report `docs/V3_PRE_PUSH_GITLEAKS.json` (local working artifact).
- Manual regex scan over changed files for AWS/private key/token/password/ElevenLabs assignment patterns.

## Results
- Gitleaks: **126 commits scanned, 0 leaks found**.
- Manual changed-file scan: **0 findings**. No `.env` files in status. No API key values found in proposed files.
- ElevenLabs key: present only in user environment; never printed/written to repo artifacts.

## .gitignore coverage
- Present: `.env`, `*.sqlite3`, `storage/`, `storage_exports/`, `qa-screenshots/`, `test_*.db`.
- Gap (low risk, no current files): `.env.local`/`.env.*` not explicitly patterned; `*.onnx`/model-cache not explicitly patterned. Model cache is outside repo (`C:\Users\chhea\AppData\Local\SNPro\model-cache\rembg`).

## External model/media
- u2netp.onnx stored outside repo in local cache; not in git status.
- qa-screenshots/ gitignored (local evidence preserved).

## Decision
No secret/credential exposure found in proposed commit set or git history scan. **PASS for secret scan**.