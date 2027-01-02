# VaporGrow

**VaporWare Labs · v0.6-dev · 28 December 2026 (Eastern)**

VaporGrow is a self-hosted garden journal and monitoring system. The first garden is a single 4 × 8 ft raised bed in Tampa Bay. The goal is to keep a record of what grew, what we did and how the plants responded, alongside sensor readings and photographs.

**The Garden Journal is live.** Gardeners can log events from a phone, attach photos and correct entries with revision history. The [Garden Calendar](docs/GARDEN_CALENDAR.md) adds shared garden tasks and a monthly view of journal records (deployment requires the explicit calendar migration).

[Project status](#project-status) · [Garden Journal](#garden-journal) · [Manage users](docs/GARDEN_USERS.md) · [Roadmap](#development-roadmap) · [Local development](#local-development) · [Verification](#verification)

## Spring 2027 mission

> Grow three healthy Italian heirloom tomato plants and Genovese basil in a continuously monitored garden, documenting the complete growing season from seed to harvest using hardware and software developed by VaporWare Labs.

### Field notes and next steps

The first two entries in BED-001 document soil preparation on December 26 and a ten-point composite soil sample on December 27. The baseline includes three photos. The sample was set out to air-dry before any new amendments. Lab submission and results are pending.

| Stage | Garden work | What to record |
| --- | --- | --- |
| Seed starting | Plan to sow 12 Italian Heirloom seeds in two six-cell trays. Germinate indoors, then introduce seedlings gradually to outdoor sunlight. Reserve the third tray for Genovese basil. | Record the actual sowing date and count, batch, tray labels, emergence and photos. |
| Soil testing | Send the dry sample to UF/IFAS. Review results before choosing amendments. | Use the same sample ID on the bag, form and journal entry. Record submission, results and applications separately. |
| Transplanting | Aim for February if conditions permit. Select three healthy seedlings. Use nursery starts if needed to protect the planting window. | Record each transplant's variety, origin, position and condition. Confirm the basil count at planting. |
| Through harvest | Water manually. Track pruning, amendments, pest observations and treatments. Check camera framing and daylight time-lapses. | Record flowering, fruit set, monitoring gaps, harvest weight, flavor and photos. |

## Project status

| Area | In place | Still to verify or build |
| --- | --- | --- |
| Home Garden | BED-001, Spring 2027, America/New_York. The selector offers the whole bed. | TOM-001 through TOM-003 are planned. No transplants were registered at commissioning. Basil IDs start at BAS-001. |
| Garden Journal | Deployed through GJ-003C with filtering, corrections, revision history, photo attachments and photo counts. | Verify a second user's session and exercise lost-response retries on a disposable database. |
| Devices | Open `#/devices` to compare all stations and cameras. Station status refreshes every 30 seconds and camera captures every minute. | [Administrator profiles and lifecycle controls](docs/DEVICES.md). The sensor selector does not filter this page. |
| Dashboard | Dedicated views, collapsible desktop navigation and mobile controls. The Journal uses the available width. | The shared full-width header merged in [PR #50](https://github.com/register76/vaporGrow/pull/50). Production verification is pending. |
| VG-001 | ESP32 and BME280 readings at roughly five-minute intervals. Dashboard shows sensor status, history and available battery samples. | Rev A carrier assembly, charge and endurance checks, then permanent installation beside the bed. |
| VL-001 | Rev C window-mounted camera, latest JPEG, archive and time-lapse playback. Daylight-only rendering configured. | Confirm a consistent view of BED-001 before transplanting. Journal photos are attached manually. |
| Weather and solar | Overview, charts, atmospheric analysis, risks, analytics, diagnostics and Eastern daylight estimates are available. | Validate models against outdoor observations. Operational tide compensation remains disabled. |
| Irrigation | Watering is manual. The journal can record it. | Soil moisture and rainfall monitoring precede any valve control. |

## Garden Journal

### Record a garden event

1. Open **Journal** and choose **+ Log event** beside **Refresh**. Select the season, activity and target. Use **Whole bed** for shared work and a registered plant for individual work.
2. Enter the local garden date, details and notes. Leave the time blank if unknown. A sensor reading is optional. Saving requires a connection to VaporGrow. If a save is unconfirmed, keep the form open and retry unchanged.
3. Save and expand the row to check the record. Use **Edit entry** in the upper right for corrections. **Revision history** shows prior values. Photos remain attached.
4. Filter by season, target, activity or source. A camera icon on a collapsed row shows the attachment count when available.

**Photos.** Select files before saving or use **Add photos** on an existing entry. Text saves first. If an upload fails, retry the same files on the saved entry. Identical files are deduplicated per entry. Supported stills include HEIC/HEIF, JPEG, PNG and static WebP, up to 12 MiB and 26 megapixels each, with 12 photos per entry. VaporGrow stores a processed JPEG and thumbnail. Keep original files separately.

### Set up or operate a garden

| Guide | Use it to |
| --- | --- |
| [GJ-001 · Database preparation](docs/GJ-001.md) | Rehearse on a copy, back up the database, apply the explicit migration and verify telemetry preservation. |
| [GJ-002 · Bed and plants](docs/GJ-002.md) | Configure the site, season and bed. Register confirmed transplants and reuse the bed across seasons. |
| [GJ-003A · Event storage](docs/GJ-003A.md) | Check field names, allowed quantities, dates, retry behavior and history pagination. |
| [GJ-003B · Authenticated API](docs/GJ-003B.md) | Configure Cloudflare Access, the local role file and the Nginx routes. Review commissioning and rollback steps. |
| [GJ-003C · Journal interface](docs/GJ-003C.md) | Log, review and correct entries. Test permissions and retries. |
| [Journal photos](docs/JOURNAL_PHOTOS.md) | Configure media storage, enable uploads and verify protected image routes. |
| [Add, change or remove a user](docs/GARDEN_USERS.md) | Grant a gardener access, verify their own session, change a role or revoke access. |

New installations require explicit setup. Starting the web service does not migrate the journal, register plants or grant users access. The deployed Home Garden panel uses the approved dimensions and planned device labels. Displaying a device there does not establish when it was installed by the bed.

The journal supports soil preparation, soil testing, sowing, transplanting, watering, fertilizer, pruning, fungicide, neem oil, growth observations, harvest and general notes.

### Who can do what

Cloudflare Access controls entry to the remote dashboard. FastAPI verifies the signed application token and checks local permissions for the configured bed on every journal request. Users absent from the role file have no journal access.

| Role | Read bed history and photos | Add entries and attach photos | Edit manual entries | See other authors' emails |
| --- | --- | --- | --- | --- |
| Viewer | Yes | No | No | No |
| Gardener | Yes | Yes | Own only | No |
| Administrator | Yes | Yes | Any in the bed | Yes |

When photos are enabled, writers can attach photos to any entry in the configured bed. All readers can see prior versions of notes.

Operators manage roles on the VM. Manual entries support [editing with revision history](docs/GJ-003C.md#correct-an-entry). The journal has no delete or irrigation commands. Keep real email mappings, credentials, tokens and operational data outside Git.

## Development roadmap

### Garden Journal milestones

The [garden and dashboard design](docs/GARDEN_JOURNAL.md) describes the field trial and longer-term goals. GJ-001 through GJ-003C are deployed. The table tracks the remaining work.

| Milestone | Outcome |
| --- | --- |
| **GJ-004 · Today and tasks (in progress)** | [Garden Calendar](docs/GARDEN_CALENDAR.md): seven-column month, due dates, overdue and completed tasks, journal entries and photo counts. Today dashboard and explicit task-to-journal linkage remain planned. |
| GJ-005 · Soil and fertilizer | Compare lab results and recommendations with dated applications, amounts, units and treated area. |
| GJ-006 · Plant history | Trace each selected transplant back to its sowing batch and follow its development. |
| GJ-007 · Environmental context | Associate events with relevant observations and flag missing or stale readings. |
| GJ-008 · Attachments (partial) | Photo uploads are live. Add lab report attachments and original-file retention. |
| GJ-009 · Harvest | Aggregate recorded harvest weights and flavor notes by plant or batch using compatible units. |
| GJ-010 · Season report | Reconstruct the season from sowing to harvest and identify gaps. |

### Photo Album and VaporLens

Keep **VL-001 (SkyCam)** at the second-floor window for sky and weather observations. **VL-002 (GardenCam)** is a proposed indoor window camera overlooking the raised bed. It has not been built. The first album can launch with journal photos and VL-001 alone.

1. **Read-only Photo Album (implemented; deployment pending).** Open Album to browse archived live camera captures and journal photo attachments together. Filters include source, capture-date range and journal season. The expanded viewer supports previous/next, swipe, JPEG download and exact journal-entry links. Highlights include every journal attachment and the camera frame closest to local noon for each camera/day. See [Photo Album](docs/PHOTO_ALBUM.md) for access, limitations and deployment checks.
2. **Expand camera organization (planned).** The album already includes each configured camera independently by ID. Add explicit camera purposes and Garden/Sky grouping in a later increment. All photos includes every available archived capture.
3. **Commission VL-002.** Verify the bed framing and capture history before enabling GardenCam in the album. Keep SkyCam running independently.

Later, explore side-by-side comparisons, plant histories and custom time-lapses. Evaluate whether VaporAI can use dated journal observations, garden photos, sky conditions and VG-001 readings together. Keep sky imagery separate from evidence of plant growth.

### Soil chemistry

Use the [UF/IFAS soil testing guide](https://ask.ifas.ufl.edu/publication/SS187) for sample preparation and submission. Record the lab, method and units for pH, phosphorus, potassium, calcium, magnesium, sulfur and any reported micronutrients. Leave missing measurements blank. Compare seasons using compatible methods. Keep lab findings separate from live readings and recommendations separate from actual applications.

### Environmental station and releases

The outdoor station and journal can progress independently. The [VG-CTRL-001 Rev A carrier](hardware/VG-CTRL-001/RevA/README.md) was ordered on December 15. Assembly and field acceptance are pending.

- [ ] Assemble Rev A and bench-test the BME280, power monitoring and telemetry with the [ESP32 firmware](firmware/vaporgrow/README.md).
- [ ] Check solar charging in daylight and battery operation overnight under the assembled node's actual load.
- [ ] Mount the shielded sensor away from electronics heat beside the bed. Record the location change and verify five-minute reports through a full day and night.

| Version | Scope | Status |
| --- | --- | --- |
| v0.3–v0.5 | Sensor integration, environmental dashboard and multiple sensors | Released |
| v0.6 | PCB integration, outdoor enclosure and solar operation | In development |
| v0.7 | Calibrated soil moisture and rainfall compared with manual observations | Planned |
| v0.8 | Garden analytics using field records | Planned |
| v0.9 | Secure remote access across the platform | Partly implemented for dashboard and journal. Wider validation planned. |
| v1.0 | Operational garden monitoring | Planned |
| v1.1 | Manual valve control with separate authorization and local safety limits | Planned |
| v1.2 | Scheduled irrigation | Planned |
| v1.3 | Closed-loop irrigation after field validation | Planned |

### Supporting projects

- **VaporCore and VaporVault.** VaporGrow runs on a Linux VM. The December 27 backup log confirmed coverage of both the system and media disks. An isolated restore test is still pending.
- **VaporAI (proposed).** Start with read-only access to structured garden records and calculated environmental summaries. Evaluate daily observations against field notes before considering image analysis. Irrigation remains manual.
- **vaporCHEF.** Use the first tomato and basil harvest in a pasta dish.

## System architecture

The Python application lives in [backend/](backend/). Run commands from the repository root. The default databases and static assets remain at their existing locations.

**Upgrading an existing installation.** Follow the [backend deployment and rollback procedure](docs/BACKEND_DEPLOYMENT.md) to update both systemd launch commands together.

The ESP32 sends measurements over the trusted LAN to FastAPI. Uvicorn runs under systemd in production. SQLite stores telemetry, power samples and the journal. The camera uses a separate latest-frame database and a dedicated media filesystem for archived images and movies. Journal photos use a separate directory on that filesystem. Remote browsers reach the application through Cloudflare Access, a tunnel and Nginx.

| Area | Implementation |
| --- | --- |
| Application | `main.py` initializes telemetry storage, receives readings, serves the dashboard and mounts the camera and journal routers. |
| Garden | `garden_migrations.py`, `garden_setup.py` and `garden_panel.py` handle setup and display. `garden_journal.py`, `garden_access.py` and `garden_api.py` handle records, identity and HTTP requests. `garden_photos.py` processes uploads and serves protected images. |
| Conditions | `weather_service.py` retrieves and caches sensor data for `weather_engine.py`. `weather_intelligence.py` and `signal_processing.py` provide the calculations. `solar.py` estimates daylight locally. |
| Camera | `cameras.py`, `camera_archive.py`, `timelapse.py` and `playback.py` handle capture delivery, storage, rendering and playback. |
| Dashboard | HTML, CSS and JavaScript in `static/` use [locally hosted Chart.js](static/vendor/chartjs/README.md). |

### Reading the dashboard

- **Navigation.** Garden opens by default after setup. Overview is the fallback without a configured garden. Each menu link opens a dedicated view. Bookmark `/#/calendar`, `/#/journal` or `/#/history` to return directly. Choose a sensor and history range to inspect temperature, humidity and measured station pressure.
- **Conditions.** The dashboard checks telemetry every 30 seconds and weather every 60 seconds. VG-001 normally reports every five minutes. Check observation age and analysis time separately. A successful request can still return partial, stale or insufficient data.
- **Weather.** The [weather and telemetry reference](docs/WEATHER_AND_TELEMETRY.md) explains thermodynamics, pressure trends, experimental forecasts, fog and condensation risks, disturbances, saturation, tide modeling, signal analysis, charts and diagnostics. Weather estimates require outdoor validation and are unsuitable as the sole basis for safety decisions.
- **Power and daylight.** Power compares connected and sleep-entry snapshots. Positive current indicates discharge and negative current indicates charging. Snapshot averages cannot establish battery life. [Solar Intelligence](docs/SOLAR.md) estimates sunrise, sunset and elevation independently of battery measurements.
- **Camera.** See [frame delivery and archive checks](docs/CAMERAS.md) and [rolling and daily time-lapses](docs/TIMELAPSE.md). Daylight mode filters rendered frames while preserving the archive. A previous movie may remain visible when too few new frames qualify.

### REST API

These are application routes. The production proxy permits selected reads and POST requests for journal entries, photo uploads, administrator device edits and garden tasks after their respective proxy updates. Use the trusted ingestion path for devices. Keep interactive API documentation local.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/dashboard`, `/docs` | Dashboard and local interactive API documentation. The remote site root serves the dashboard. |
| POST / GET | `/api/readings` | Submit a device report or retrieve recent readings locally. |
| GET | `/api/sensors`, `/api/history`, `/api/power` | Sensor discovery, history and power samples. |
| GET | `/api/weather`, `/api/solar` | Weather report for a sensor and solar estimates for the site. |
| POST | `/api/cameras/{camera}/frames` | Authenticated camera upload. |
| GET | `/api/cameras`, `/api/cameras/{camera}/latest.jpg` | Camera status and latest image. |
| GET | `/api/cameras/VL-001/timelapse` | Movie catalog. Use GET or HEAD on the same path with `/{key}.mp4` appended for playback. |
| GET / POST | `/api/garden/calendar` | Scoped monthly garden tasks and journal summaries; create or update a shared task. Requires [calendar migration](docs/GARDEN_CALENDAR.md). |
| GET / POST | `/api/garden/devices` | Installation device profiles. Administrators can edit settings and see maintenance notes. |
| GET | `/api/garden/me` | Verified identity, role, write permission, photo availability and configured garden scope. |
| GET / POST | `/api/garden/entries` | Read filtered history with available photo counts. Use `?revisions_for={id}` for prior versions. POST creates an entry or edits one with `entry_id`, `version` and a fresh `request_id`. |
| GET / POST | `/api/garden/entries/{id}/photos` | List attachments or upload one still image. |
| GET | `/api/garden/entries/{id}/photos/{digest}/{size}` | Retrieve a protected `thumb` or `image`. |
| GET | `/api/garden/album` | Authenticated, paginated read-only album catalog. |
| GET | `/api/garden/album/cameras/{camera}/{captured_ms}/{size}` | Protected archived camera JPEG or on-demand thumbnail. |
| GET | `/api/garden/album/entries/{id}` | Read the exact authorized journal entry linked to an album photo. |

## Local development

Use a separate Linux checkout with Python 3.12, SQLite with JSON support and Node.js 18 or later for dashboard tests. The camera rendering workflow also needs FFmpeg and ffprobe. Set the database paths **before importing the application** because importing `main.py` initializes storage.

```bash
git clone git@github.com:register76/vaporGrow.git
cd vaporGrow
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt

export VG_DEV_DIR="$(mktemp -d)"
export VAPORGROW_DB_PATH="$VG_DEV_DIR/vaporgrow.db"
export VAPORGROW_CAMERA_DB="$VG_DEV_DIR/cameras.db"
unset VAPORGROW_GARDEN_ACCESS VAPORGROW_CAMERA_KEYS VAPORGROW_JOURNAL_PHOTOS
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open [the dashboard](http://127.0.0.1:8000/dashboard) or [API docs](http://127.0.0.1:8000/docs). In a second terminal, try the requests below. On a fresh database the sensor list and history are empty and the weather request returns 404 until the sensor reports. The journal API returns 503 until configured. Stop the development server before following the journal setup guides on a disposable database.

```bash
curl 'http://127.0.0.1:8000/api/sensors'
curl 'http://127.0.0.1:8000/api/history?hours=24&sensor_id=vg-001'
curl 'http://127.0.0.1:8000/api/weather?sensor_id=vg-001'
```

## Verification

Run from the repository root in a development checkout. Test requirements include the HTTP client used by FastAPI integration tests.

```bash
python3 -m venv .venv-test
.venv-test/bin/python -m pip install -r tests/requirements.txt
.venv-test/bin/python -m pip check
.venv-test/bin/python -m unittest discover -s tests -q
node --test tests/*.cjs
```

**Verified baseline through [PR #50](https://github.com/register76/vaporGrow/pull/50)**

The isolated regression run passed **395 Python tests and 115 dashboard tests (510 total)**. The merged tree at `587c929` matches the tested source. Browser checks used simulated API responses. Verify the deployed dashboard separately with the sidebar open and collapsed and on a phone.

For the earlier access and proxy checks, see the [commissioning record](docs/GJ-003B.md#commissioning-record--25-december-2026-eastern).

Develop on a branch from `main`, test with isolated data, review the pull request and verify the deployed behavior separately. Keep database files, generated media and local configuration out of source control. See [engineering guidance](AGENTS.md) for project conventions.

## VaporWare Labs

VaporGrow is part of [VaporWare Labs](https://vaporwarelabs.org), an independent engineering project exploring embedded systems, self-hosted software and automation. Distributed under the [MIT License](LICENSE).

**Observe. Understand. Automate. · VW4E**
