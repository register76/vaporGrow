# Add a VaporGrow journal user

Use this guide after [GJ-003B setup](GJ-003B.md). For someone who will record
watering or harvests, choose **gardener**. Use their own sign-in email so
their entries have the correct author. No application release or restart is
needed. The operator needs Cloudflare policy access and sudo on the VM.

Cloudflare Access controls who can reach the **whole dashboard**, including
camera and monitoring views. The VM separately controls journal permissions
for the configured bed. Every journal role can read all notes for that bed.
There is no journal-only account or per-person note privacy.

| Role | Read history | Add entries | See other authors' emails |
| --- | --- | --- | --- |
| viewer | Yes | No | No |
| gardener | Yes | Yes | No |
| administrator | Yes | Yes | Yes |

Gardeners may edit their own manual entries. Administrators may edit any manual entry in the configured bed. All readers can see previous versions. No role grants irrigation control, user management in the browser or deletion.

## 1. Check Cloudflare Access

1. Open **Zero Trust → Access controls → Applications**. Select **grow** and
   verify the hostname is `grow.vaporwarelabs.org`. Review its policies.
2. If the person already qualifies for access, leave Cloudflare unchanged.
   Otherwise check whether the Allow policy or its group is shared with
   other applications. Avoid granting access to other services. Use a
   grow-only policy with equivalent login and security requirements if shared.
3. For a grow-only email allowlist, add the person's exact address to the
   existing **Include → Emails** list. Preserve existing users, Require rules
   and exclusions. Include rules are alternatives. Adding an alternative to
   a group restriction can broaden access. Never use Everyone or Bypass.
4. Save and have the new user open the dashboard in a separate browser
   profile. Confirm they signed in with the intended address. A user who
   passes Access but has no journal role should receive 403 at
   [/api/garden/me](https://grow.vaporwarelabs.org/api/garden/me).

See [Cloudflare policy management](https://developers.cloudflare.com/cloudflare-one/access-controls/policies/policy-management/)
and [rule behavior](https://developers.cloudflare.com/cloudflare-one/access-controls/policies/).

## 2. Add one local role

On the VM as `register`, stage a private copy next to the active file.
Run the blocks in the same shell. Keep the real configuration outside Git.
Coordinate with other operators so only one person edits at a time.

```bash
cfg=/etc/vaporgrow/garden-access.yaml
candidate=$(sudo mktemp /etc/vaporgrow/.access.XXXXXXXX) &&
sudo install -o root -g register -m 0640 "$cfg" "$candidate" &&
sudoedit "$candidate"
```

Add the helper line beneath the existing owner, as shown below.
Replace the example gardener email with the real sign-in address. Keep
the actual owner, issuer, audience, origin, site ID and bed ID unchanged.
Use spaces and only one role per email. Email matching ignores case.

```yaml
users:
  owner@example.org: administrator
  helper@example.org: gardener
```

After saving the candidate, validate with the production loader and replace
the live file atomically. The command checks that an existing administrator
remains, preserves the previous file and prints its rollback path. If it
fails before replacement, fix the candidate with `sudoedit "$candidate"`
and retry. Do not paste the file or credentials into chat or tickets.

```bash
(
  set -eu
  cd "$HOME/vaporgrow"
  test "$cfg" = /etc/vaporgrow/garden-access.yaml
  test -f "$candidate"
  .venv/bin/python - "$cfg" "$candidate" <<'PY'
from dataclasses import replace
from sys import argv
from vaporgrow.garden_access import load_access

old, new = map(load_access, argv[1:])
if replace(new, users=old.users) != old:
    raise SystemExit("Non-role settings changed")
changed = [email for email in old.users.keys() | new.users.keys()
           if old.users.get(email) != new.users.get(email)]
if len(changed) != 1:
    raise SystemExit("Expected exactly one user change")
if not any(role == "administrator" and new.users.get(email) == role
           for email, role in old.users.items()):
    raise SystemExit("Keep an existing administrator")
print("Role change:", old.users.get(changed[0]), "->", new.users.get(changed[0]))
PY
  read -r -p 'Apply this change? Type APPLY: ' answer
  test "$answer" = APPLY
  backup=$(sudo mktemp /etc/vaporgrow/.previous.XXXXXXXX)
  sudo install -o root -g register -m 0640 "$cfg" "$backup"
  echo "Previous file: $backup"
  sudo chown root:register "$candidate"
  sudo chmod 0640 "$candidate"
  sudo mv -T "$candidate" "$cfg"
)
```

## 3. Verify with the new user's session

Have the user open [their identity](https://grow.vaporwarelabs.org/api/garden/me)
and check the email, role, site and bed. Expect `can_write: true` for a
gardener or administrator and `false` for a viewer. Then open
[journal history](https://grow.vaporwarelabs.org/api/garden/entries).
An empty items list is valid. Check the owner's session still reports
administrator. These read-only checks do not submit a production entry.

- A Cloudflare denial before the dashboard loads means review the Access policy.
- For a journal 401, sign in again and verify the issuer, application AUD and forwarded assertion.
- For a journal 403 after login, check the signed-in email and local role.
- For a 503, check file permissions, YAML, signing-key connectivity and service logs.

## Change, revoke or undo

- To change a role, repeat step 2 and edit that user's role. To revoke
  journal access, remove their line. Check the next request returns 403
  while the user still has dashboard access. Historical entries remain.
- For complete removal, also remove dashboard eligibility in Cloudflare,
  check other matching policies and revoke the user's active Access session.
  Remove old mappings before email reassignment.
- To undo the most recent local edit, verify no intervening changes, then
  run `sudo mv -T /etc/vaporgrow/.previous.XXXXXXXX "$cfg"` using the exact
  backup path printed above in the same shell. This consumes that backup
  and restores all prior roles. Reverse any Cloudflare policy change
  separately. Recheck both sessions.
