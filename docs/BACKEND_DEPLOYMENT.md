# Moving VaporGrow to backend/

Use this procedure once, after merging the package move. Plan a brief ingestion interruption. No database migration, dependency update, media move or Nginx change is required. Use the existing service account on the application VM. Run each block from the repository root in the same Bash session. Stop on any failed check. Keep the rollback instructions outside the checkout.

## Prepare while the old application is running

Confirm a recent backup covers both databases and the media disk. Record the last sensor timestamp, journal count, a known photo and the latest camera frame. Check the service's actual database overrides locally. Defaults remain `$PWD/vaporgrow.db` and `$PWD/cameras.db`. Stop if a configured database is missing or the media mount is wrong.

```bash
cd ~/vaporgrow
umask 077
git status --short --branch
git fetch origin main
OLD=$(git rev-parse HEAD)
NEW=$(git rev-parse origin/main)
git log --oneline "$OLD..$NEW"
git diff --stat "$OLD" "$NEW"
systemctl show vaporgrow vaporgrow-timelapse -p WorkingDirectory -p ExecStart
systemctl is-active vaporgrow nginx vaporgrow-timelapse.timer
findmnt -M /var/lib/vaporgrow-media
APP=/etc/systemd/system/vaporgrow.service.d/90-backend.conf
JOB=/etc/systemd/system/vaporgrow-timelapse.service.d/90-backend.conf
SAVE=$(mktemp -d "$HOME/backend-release.XXXXXXXX")
printf '%s\n' "$OLD" > "$SAVE/old"
git show "$NEW:docs/BACKEND_DEPLOYMENT.md" > "$SAVE/runbook.md"
printf 'Recovery directory %s\n' "$SAVE"
```

Require clean main, only the reviewed change, active app, proxy and timer, and both working directories at the repository root. If the timer is intentionally disabled, omit timer stop/start commands and preserve that state. Inspect `systemctl cat` for both services privately. Do not paste secrets into logs. Prepare two files named `app.conf` and `job.conf` in the recovery directory. Each contains these first two lines followed by the **complete effective ExecStart line** copied from the corresponding unit with only the module changed.

```ini
[Service]
ExecStart=
```

| File | Original argument | Replacement |
| --- | --- | --- |
| app.conf | `main:app` | `backend.main:app` |
| job.conf | `-m timelapse` | `-m backend.timelapse` |

Preserve interpreters, flags, bind address and environment. If a wrapper or another launch form is used, adapt and test it separately before proceeding. Check cron and external scripts for old imports. Use these overrides with the existing units, without replacing their base files.

## Cut over

Run in Bash. If the timer stops but the renderer is active, let it finish before retrying. If a preflight check fails, leave existing overrides alone. After cutover begins, use recovery below on any failure.

```bash
(
  set -eu
  test "$(git branch --show-current)" = main
  test "$(git rev-parse HEAD)" = "$OLD"
  test -z "$(git status --porcelain)"
  git merge-base --is-ancestor "$OLD" "$NEW"
  for file in "$APP" "$JOB"; do
    sudo test ! -e "$file"
    sudo test ! -L "$file"
  done
  grep -F 'backend.main:app' "$SAVE/app.conf"
  grep -F 'backend.timelapse' "$SAVE/job.conf"
  sudo systemctl stop vaporgrow-timelapse.timer
  test "$(systemctl show -p ActiveState --value vaporgrow-timelapse)" = inactive
  touch "$SAVE/begun"
  sudo systemctl stop vaporgrow
  git merge --ff-only "$NEW"
  sudo install -D -m 644 "$SAVE/app.conf" "$APP"
  sudo install -D -m 644 "$SAVE/job.conf" "$JOB"
  sudo systemctl daemon-reload
  sudo systemd-analyze verify vaporgrow.service vaporgrow-timelapse.service
  systemctl show vaporgrow vaporgrow-timelapse -p ExecStart
  sudo systemctl start vaporgrow
)
```

## Accept or roll back

Confirm both effective commands match the intended revision. Allow startup to complete. Check each response and compare with the baseline.

```bash
systemctl is-active vaporgrow nginx
curl -fsS http://127.0.0.1:8000/dashboard | grep 'journal.js?v='
curl -fsS http://127.0.0.1:8000/static/journal.js -o /dev/null
curl -fsS http://127.0.0.1:8000/api/sensors
curl -fsS http://127.0.0.1:8000/api/cameras
```

Check existing journal entries and photo playback through the authenticated dashboard. Verify the next sensor update. On success restart the timer with `sudo systemctl start vaporgrow-timelapse.timer` and check `systemctl list-timers vaporgrow-timelapse.timer`. Check the next render's exit status and output. Roll back on startup errors, missing history, broken assets or renderer import failures.

## Recovery

If reconnecting, return to the repository, set SAVE to the recorded directory and restore APP and JOB from the preparation block. Only remove this release's two overrides. Stop if another operator has modified them. Wait for any running render to finish.

```bash
(
  set -eu
  test -f "$SAVE/begun"
  OLD=$(cat "$SAVE/old")
  git cat-file -e "$OLD:main.py"
  test -z "$(git status --porcelain)"
  sudo systemctl stop vaporgrow-timelapse.timer
  test "$(systemctl show -p ActiveState --value vaporgrow-timelapse)" = inactive
  sudo systemctl stop vaporgrow
  git switch --detach "$OLD"
  sudo rm -f -- "$APP" "$JOB"
  sudo systemctl daemon-reload
  systemctl show vaporgrow vaporgrow-timelapse -p ExecStart
  sudo systemctl start vaporgrow
)
```

Repeat acceptance checks with the original commands and restart the timer after success. Leave HEAD detached at the known-good commit until a corrected release is ready. Keep the live databases in place to retain new writes. If recovery fails, inspect the service journal and investigate before restoring data.

## Rehearsal scope

A disposable checkout exercised the original and upgraded Uvicorn targets, static JS, dashboard, sensor and camera endpoints, renderer imports, unit verification, a simulated outage and return to the original checkout and commands. Both SQLite files passed integrity checks and a post-upgrade marker survived. Live systemd control, scheduled rendering on the mounted archive, device traffic and authenticated access require VM verification.
