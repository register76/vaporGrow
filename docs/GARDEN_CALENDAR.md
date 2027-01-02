# Garden Calendar

Open **Calendar** from the garden navigation. The Sunday-through-Saturday
month grid shows the garden's local calendar dates, not browser UTC dates.
Use the arrows to change month, Today to return to the current garden day,
and Refresh to check changes from other gardeners.

- Select any date to see its agenda, including planned work and recorded
  journal entries. On small screens the seven columns remain visible;
  colored bars indicate scheduled tasks, while outlined icons distinguish
  recorded journal activity types. Desktop calendar chips and the selected-day
  agenda show the journal icon and its activity label together. Unknown activity
  types use the generic note icon. Select a date to see full labels and details.
- Gardeners and administrators can add a task with a title, category, due
  date and optional notes. Edit its date, title, category or notes, mark
  it complete, reopen it, or set it to Cancelled. The completion action
  opens the task form for confirmation. Cancelled tasks remain recoverable.
- Past-due planned tasks are marked overdue. Completed and cancelled tasks
  are distinct from actual journal observations: completing a task does
  not invent a journal entry or operate equipment.
- Journal entries appear on their recorded event date, with an exact
  journal link and attached-photo count when available. This is not an
  archive of camera frames or an EXIF capture-date view. Open Album for
  those photos. Unknown attachment counts remain unknown.
- Tasks are shared by the configured bed's writers, rather than private
  to an individual author. Viewers see the same calendar but no write
  controls. No reminder delivery, recurrence, weather-driven rescheduling,
  automatic irrigation or journal-task linkage is introduced here.

## Storage and API

Calendar plans are stored separately in `garden_tasks`; journal rows,
photos, telemetry and device settings are unchanged. The additive
migration creates one table and one date index, never on startup or on
a request. It requires the existing journal v1 schema and an existing
database. A partial/unexpected calendar schema is rejected.

Both routes use the existing GardenRoute authentication, scoped bed,
role checks, same-origin and journal header protections, JSON size limit
and private no-store cache policy. No scope or user identity is accepted
from the body. All existing routes and roles remain unchanged.

- GET `/api/garden/calendar?month=2027-01` requires a month in
  YYYY-MM form (1900 through 9998). Returns the configured timezone,
  garden-local today, write permission, tasks, journal summaries and
  `truncated`. Each source is limited to its first 1,000 items in date
  order; the UI explicitly indicates truncation. No photos are copied.
- POST `/api/garden/calendar` accepts a UUIDv4 `id`, null `version`
  for creation or the current integer version for an edit, ISO `due_date`,
  `title` (1–120 characters), `category` (planting, watering, maintenance,
  fertilizer, harvest, other), optional `notes` (up to 2,000 characters),
  and `status` (planned, completed, cancelled).
- Each successful change advances its version (creation starts at zero).
  Stable task IDs and unchanged retries prevent duplicate records after
  a lost response. A stale conflicting change receives 409. Refresh and
  reconcile before editing again. A completion timestamp is recorded in
  UTC, and cleared if the task is reopened or cancelled.
- No deletion route or cross-bed identity access is provided. Creator and
  most recent editor are stored internally but not returned by the API.
  This is not a revision-history system.

## Deployment

Requires explicit owner approval. Run Python and Node regression suites
in an isolated checkout. Back up the existing application commit,
Nginx configuration, and operational database, and verify media mount
and service state using the established deployment procedure.

After reviewing and merging the calendar PR, with the application stopped
and no other writers, use the application's existing Python environment
from its checkout. Verify the actual configured database path first.
Run the offline migration against that path with a **new, nonexistent**
backup destination. Example for the standard host layout:

```bash
# Example only; use the actual service interpreter and validated DB path.
python3 -m backend.garden_calendar \
    --database /home/register/vaporgrow/vaporgrow.db \
    --backup /home/register/vaporgrow-backups/calendar-pre-migration.db
```

The migration checks integrity and foreign keys, reserves the SQLite writer,
creates and verifies a consistent backup, then adds the table/index in
one transaction. Repeating the migration after success is a no-op; backup
files are not overwritten. Retain the database and backup outside Git.
If a migration fails, stop and inspect the cause before starting the new
application. Do not delete or recreate operational data.

Extend the existing Cloudflare-protected Nginx allowlist with exactly one
additional POST exception in its method map, and one exact read/write
location in the grow server; preserve all other routes and the default deny.

```nginx
# In the existing map:
~^POST:/api/garden/calendar$ 1;

# In the existing grow server:
location = /api/garden/calendar {
    proxy_cache off;
    proxy_pass http://127.0.0.1:8000;
}
```

Restart the application after migration and validate the new GET and POST
unauthenticated responses directly on the backend (401). Validate
`sudo nginx -t`, reload Nginx and allow the new workers to take over before
repeating the loopback request through the proxy with the existing Host
header. Both unsigned GET and POST should return 401 when reaching the new
backend; other write methods remain blocked. Check the existing device,
journal, photo, camera and timelapse routes and services.

Sign in as a gardener or administrator, open Calendar and verify the
month, tasks, journal records and photo counts. Use an actual garden
task (or a disposable deployment for artificial test data) to confirm
creating, editing, completing and reopening from a second browser.
Verify a viewer cannot write, direct deep links and mobile day selection
work, and an expired Access session is denied. Check database integrity
and telemetry continuity.

## Rollback

Revert the application to the previous verified commit and restore the
previous Nginx configuration; validate and reload, restart the prior
service and check telemetry and media. The new table is additive and the
older application ignores it. **Keep the live database, calendar table and
all new records.** Do not restore the pre-migration snapshot over later
telemetry or task records. Use the verified snapshot only for disaster
recovery under separate owner authorization.
