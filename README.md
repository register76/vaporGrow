# VaporGrow

**VaporWare Labs · v0.6-dev · 25 December 2026 (Eastern)**

VaporGrow is a self-hosted garden journal and monitoring system. The first garden is a single 4 × 8 ft raised bed in Tampa Bay. The goal is to keep a record of what grew, what we did and how the plants responded, alongside sensor readings and photographs.

**Next up is GJ-003C.** The authenticated journal API is running. The next step is to enter a real garden activity on a phone and find it in the desktop history. The current dashboard shows the garden plan and monitoring panels.

[Project status](#project-status) · [Garden Journal](#garden-journal) · [Manage users](docs/GARDEN_USERS.md) · [Roadmap](#development-roadmap) · [Local development](#local-development) · [Verification](#verification)

## Spring 2027 mission

> Grow three healthy Italian heirloom tomato plants and Genovese basil in a continuously monitored garden, documenting the complete growing season from seed to harvest using hardware and software developed by VaporWare Labs.

Protect the planting window first. Keep watering manual and record work even when a sensor is offline. If the form is still in development, keep dated notes for later entry.

| When | Garden work | What to record |
| --- | --- | --- |
| Before amendments | Check for regrowth after cutting the grass cover crop and leaving it on the bed. Take a composite soil sample. | Bed and sample IDs, collection date, lab submission and results. Leave the cutback date open until confirmed. |
| Late December or early January | Start Italian heirloom tomato seeds and plan the Genovese basil sowing. | Variety, batch, sowing date, emergence and first photographs. |
| February, if conditions permit | Select three tomato plants for transplant. Register each plant as it goes into the bed. | Plant ID, date, position and condition. Confirm the basil count in the garden. |
| Through harvest | Track watering, pruning, amendments, pest observations, treatments and growth. Check the camera framing and daylight time-lapses. | Flowering, fruit set, observations, monitoring gaps, harvest weight, flavor and photos. |

## Project status

| Area | In place | Still to verify or build |
| --- | --- | --- |
| Home Garden | BED-001, Spring 2027, America/New_York. The selector offers the whole bed. | TOM-001 through TOM-003 are planned. No transplants were registered at commissioning. Basil IDs start at BAS-001. |
| Garden Journal | SQLite schema, bed setup, validated storage, history and role-based API deployed through GJ-003B. | First production write, second user's live session and GJ-003C interface. |
| VG-001 | ESP32 and BME280 readings at roughly five-minute intervals. Dashboard shows sensor status, history and available battery samples. | Rev A carrier assembly, charge and endurance checks, then permanent installation beside the bed. |
| VL-001 | Rev C window-mounted camera, latest JPEG, archive and time-lapse playback. Daylight-only rendering configured. | Confirm the garden view after transplant and associate photos with events. |
| Weather and solar | Overview, charts, atmospheric analysis, risks, analytics, diagnostics and Eastern daylight estimates are available. | Validate models against outdoor observations. Operational tide compensation remains disabled. |
| Irrigation | Watering is manual. The journal can record it. | Soil moisture and rainfall monitoring precede any valve control. |

## Garden Journal

### Set up or operate a garden

| Guide | Use it to |
| --- | --- |
| [GJ-001 · Database preparation](docs/GJ-001.md) | Rehearse on a copy, back up the database, apply the explicit migration and verify telemetry preservation. |
| [GJ-002 · Bed and plants](docs/GJ-002.md) | Configure the site, season and bed. Register confirmed transplants and reuse the bed across seasons. |
| [GJ-003A · Event storage](docs/GJ-003A.md) | Check field names, allowed quantities, dates, retry behavior and history pagination. |
| [GJ-003B · Authenticated API](docs/GJ-003B.md) | Configure Cloudflare Access, the local role file and the Nginx routes. Review commissioning and rollback steps. |
| [Add, change or remove a user](docs/GARDEN_USERS.md) | Grant a gardener access, verify their own session, change a role or revoke access. |

New installations require explicit setup. Starting the web service does not migrate the journal, register plants or grant users access. The deployed Home Garden panel uses the approved dimensions and planned device labels. Displaying a device there does not establish when it was installed by the bed.

Record shared activities against the whole bed. Use a registered plant for individual work. The API accepts soil preparation, soil testing, sowing, transplanting, watering, fertilizer, pruning, fungicide, neem oil, growth observations, harvest and notes. A local date is required. Omit the time if it is unknown. A repeated submission with the same actor, request ID and content returns the saved entry.

### Who can do what

Cloudflare Access controls entry to the remote dashboard. FastAPI verifies the signed application token and checks local permissions for the configured bed on every journal request. Users absent from the role file have no journal access.

| Role | Read all bed notes | Add entries | See other authors' email addresses |
| --- | --- | --- | --- |
| Viewer | Yes | No | No |
| Gardener | Yes | Yes | No |
| Administrator | Yes | Yes | Yes |

Operators manage roles on the VM. Manual entries support [editing with revision history](docs/GJ-003C.md#correct-an-entry). The journal has no delete or irrigation commands. Keep real email mappings, credentials, tokens and operational data outside Git.

## Development roadmap

### Garden Journal milestones

The [garden and dashboard design](docs/GARDEN_JOURNAL.md) describes the field trial and longer-term goals. GJ-001 through GJ-003B are deployed. The remaining steps are planned.

| Milestone | Outcome |
| --- | --- |
| **GJ-003C · Next** | Add a collapsible desktop sidebar, a mobile Log Event form, activity-specific fields, role feedback and a chronological table. Keep weather, power, camera and sensor warnings accessible. |
| GJ-004 · Today and tasks | Show the next action and last completed work. Track soil sampling, submission and results separately. |
| GJ-005 · Soil and fertilizer | Compare lab results and recommendations with dated applications, amounts, units and treated area. |
| GJ-006 · Plant history | Trace each selected transplant back to its sowing batch and follow its development. |
| GJ-007 · Environmental context | Associate events with relevant observations and flag missing or stale readings. |
| GJ-008 · Photos | Attach photos and lab reports while preserving originals on media storage. |
| GJ-009 · Harvest | Record yield and flavor by plant or batch and aggregate compatible units. |
| GJ-010 · Season report | Reconstruct the season from sowing to harvest and identify gaps. |

**First field trial.** Save a real soil preparation or sowing event from a phone with the station disconnected and the server reachable. Retry the submission and confirm exactly one entry appears after a desktop refresh. Preserve unsaved input when a request fails. Verify a correction retains the original in revision history.

### Soil chemistry

Use the [UF/IFAS soil testing guide](https://ask.ifas.ufl.edu/publication/SS187) for the planned baseline before compost, lime or fertilizer. Record the lab, method and units for pH, phosphorus, potassium, calcium, magnesium, sulfur and any reported micronutrients. Leave missing measurements blank. Compare seasons using compatible methods. Keep lab findings separate from live readings and recommendations separate from actual applications.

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

VaporGrow runs on a Linux VM on **vaporCORE**. Browser-based Proxmox administration through Cloudflare Access is a separate infrastructure priority before extended travel. **vaporVAULT** handles nightly VM backups. Keep backup checks in place. Defer **vaporAI** photo analysis until garden observations can be used to check its findings. The harvest goal for **vaporCHEF** is a tomato and basil pasta dish.

## System architecture

The ESP32 sends measurements over the trusted LAN to FastAPI. Uvicorn runs under systemd in production. SQLite stores telemetry, power samples and the journal. The camera uses a separate latest-frame database and a dedicated media filesystem for archived images and movies. Remote browsers reach the application through Cloudflare Access, a tunnel and Nginx.

| Area | Implementation |
| --- | --- |
| Application | `main.py` initializes telemetry storage, receives readings, serves the dashboard and mounts the camera and journal routers. |
| Garden | `garden_migrations.py`, `garden_setup.py` and `garden_panel.py` handle setup and display. `garden_journal.py`, `garden_access.py` and `garden_api.py` handle records, identity and HTTP requests. |
| Conditions | `weather_service.py` retrieves and caches sensor data for `weather_engine.py`. `weather_intelligence.py` and `signal_processing.py` provide the calculations. `solar.py` estimates daylight locally. |
| Camera | `cameras.py`, `camera_archive.py`, `timelapse.py` and `playback.py` handle capture delivery, storage, rendering and playback. |
| Dashboard | HTML, CSS and JavaScript in `static/` use [locally hosted Chart.js](static/vendor/chartjs/README.md). |

### Reading the dashboard

- **Garden and history.** Home Garden appears above the environmental overview after setup. The existing section links navigate the monitoring panels. Choose a sensor and history range to inspect temperature, humidity and measured station pressure.
- **Conditions.** The dashboard checks telemetry every 30 seconds and weather every 60 seconds. VG-001 normally reports every five minutes. Check observation age and analysis time separately. A successful request can still return partial, stale or insufficient data.
- **Weather.** The [weather and telemetry reference](docs/WEATHER_AND_TELEMETRY.md) explains thermodynamics, pressure trends, experimental forecasts, fog and condensation risks, disturbances, saturation, tide modeling, signal analysis, charts and diagnostics. Weather estimates require outdoor validation and are unsuitable as the sole basis for safety decisions.
- **Power and daylight.** Power compares connected and sleep-entry snapshots. Positive current indicates discharge and negative current indicates charging. Snapshot averages cannot establish battery life. [Solar Intelligence](docs/SOLAR.md) estimates sunrise, sunset and elevation independently of battery measurements.
- **Camera.** See [frame delivery and archive checks](docs/CAMERAS.md) and [rolling and daily time-lapses](docs/TIMELAPSE.md). Daylight mode filters rendered frames while preserving the archive. A previous movie may remain visible when too few new frames qualify.

### REST API

These are application routes. The production proxy permits selected reads and only one journal POST. Use the trusted ingestion path for devices. Keep interactive API documentation local.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/dashboard`, `/docs` | Dashboard and local interactive API documentation. The remote site root serves the dashboard. |
| POST / GET | `/api/readings` | Submit a device report or retrieve recent readings locally. |
| GET | `/api/sensors`, `/api/history`, `/api/power` | Sensor discovery, history and power samples. |
| GET | `/api/weather`, `/api/solar` | Weather report for a sensor and solar estimates for the site. |
| POST | `/api/cameras/{camera}/frames` | Authenticated camera upload. |
| GET | `/api/cameras`, `/api/cameras/{camera}/latest.jpg` | Camera status and latest image. |
| GET | `/api/cameras/VL-001/timelapse` | Movie catalog. Use GET or HEAD on the same path with `/{key}.mp4` appended for playback. |
| GET | `/api/garden/me` | Verified identity, role, write permission and configured garden scope. |
| GET / POST | `/api/garden/entries` | Retrieve filtered history or submit one authorized manual entry. |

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
unset VAPORGROW_GARDEN_ACCESS VAPORGROW_CAMERA_KEYS
.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8000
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
.venv-test/bin/python -m pip install -r requirements-test.txt
.venv-test/bin/python -m pip check
.venv-test/bin/python -m unittest discover -s tests -q
node --test tests/*.cjs
```

**Recorded baseline · 25 December 2026 Eastern · `808e0b5`**

The isolated VM run passed **383 Python tests and 103 dashboard tests (486 total)**. The six journal access tests are included in the Python count. All ten production proxy checks passed separately. The owner verified administrator identity and empty journal history through the browser. See the [commissioning record](docs/GJ-003B.md#commissioning-record--25-december-2026-eastern) for the scope of verification.

Develop on a branch from `main`, test with isolated data, review the pull request and verify the deployed behavior separately. Keep database files, generated media and local configuration out of source control. See [engineering guidance](AGENTS.md) for project conventions.

## VaporWare Labs

VaporGrow is part of [VaporWare Labs](https://vaporwarelabs.org), an independent engineering project exploring embedded systems, self-hosted software and automation. Distributed under the [MIT License](LICENSE).

**Observe. Understand. Automate. · VW4E**
