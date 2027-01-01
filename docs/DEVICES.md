# Device management

Open **Devices** at `#/devices`. All configured garden roles can read profiles.
Only administrators can edit them or see maintenance notes. The registry covers
this installation, just like sensor and camera discovery. Use the exact sensor
or camera ID. Names are display labels. A station and camera can share an ID.
Firmware, hardware and location are manual records. Do not store credentials here.

## Initial setup for the Rev A transition

After deployment, sign in as administrator. Open **Edit device** on each
card, save, and verify after a reload. Use the following settings for this
deployment only. Leave dates blank when unknown.

| Device | Name | Lifecycle | Expected seconds |
| --- | --- | --- | --- |
| vg-001 | Original prototype | Retired | 300 |
| vg-002 | Rev A controller | Commissioning | 300 |
| VL-001 | SkyCam | Operational | Use the configured camera cadence |

Record VG-001 parts reuse in its maintenance notes. For VG-002 enter
VG-CTRL-001 as the hardware model and A as revision. Set Operational only
once readings represent garden conditions. The selector favors operational
stations, then commissioning stations, and preserves a manual selection.

Unsaved profiles default to operational to preserve existing installations.
The two VG stations default to 300 seconds, other stations to 30 seconds
and cameras to 600 seconds. The interval is an expectation in the dashboard.
It cannot reprogram the device. Connectivity is independent of lifecycle.
Station status uses three intervals, as does camera capture freshness.
The Devices page keeps raw readings and timestamps visible even when stale.

Only operational stations get live weather, risk and signal analysis.
Commissioning pauses analysis while allowing bench monitoring. Standby and
retired additionally suppress offline and stale power warnings. History, raw
power samples, captures and ingestion remain available. A retired device that
reports again can still show online. No automatic deletion or device shutdown
occurs. Moving from any inactive state to operational starts analysis after the
latest reading ID at save time. Previous history remains available for inspection.
Date fields document events and do not alter that boundary. Editing an already
operational station preserves its analysis window.

## Deployment

1. Record the old commit and back up the active SQLite database with the SQLite
   backup API. Verify integrity. Back up the Nginx site and method map.
2. Fast-forward the clean checkout to the reviewed merge. The existing
   backend.main:app service creates device_registry on startup. No firmware,
   camera database, timer or Python package changes are needed.
3. In the existing Nginx method map from GJ-003B, preserve the journal and
   photo rules and insert this one entry before the closing brace.

```nginx
~^POST:/api/garden/devices$ 1;
```

4. In the grow server, mirror the trusted proxy headers and Access assertion
   handling from the existing journal location. Keep the server method guard.

```nginx
location = /api/garden/devices {
    client_max_body_size 64k;
    proxy_cache off;
    proxy_pass http://127.0.0.1:8000;
}
```

5. Check that the existing static location serves /static/devices.js.
   Run `sudo nginx -t`, restart vaporgrow and reload nginx. Check service health.
   With Access configured, unsigned loopback GET and POST to the new path should
   return 401. POST /api/readings through Nginx must remain blocked. Verify the
   existing journal. GET and POST profiles are private and uncached. POST requires
   the exact configured Origin, X-VaporGrow-Journal header set to 1, JSON, and
   current version (0 for first save). A conflicting update returns 409.
6. Apply the initial profiles above. Confirm /api/sensors reports 300 for both
   stations, raw History still shows VG-001, and /api/weather returns 409 for
   inactive stations. Test the dialog at phone and desktop widths. Verify
   a non-admin cannot edit devices or read maintenance notes.

## Rollback

Restore the saved proxy configuration and validate before reloading. Restore
the previous application commit and restart vaporgrow. The old code ignores
the additive table. Leave the database in place to retain new readings and
profiles. The old build resumes its previous analytics and interval behavior,
including a 30-second fallback for VG-002. Verify sensor and journal reads.
