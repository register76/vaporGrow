# Garden camera integration

VaporGrow keeps one JPEG per camera in a separate SQLite database. The Pi retains its local archive. No camera credentials means an empty camera list, hidden panel and rejected uploads.

## Stage the VM first

1. Install the updated requirements.txt in the service environment. Pillow is required even when cameras are disabled. For development, install tests/requirements.txt and run `python -m unittest discover -s tests -q` and `node --test tests/*.cjs` in an isolated checkout.
2. Generate a separate key per camera with `openssl rand -hex 32`. Transfer it privately. Keep secrets outside the repository, logs and screenshots. Supply these environment variables to the VaporGrow service through a protected systemd EnvironmentFile. Replace the placeholder with the 64 lowercase hex characters.

```ini
VAPORGROW_CAMERA_KEYS='{"VL-001":"REPLACE_WITH_KEY"}'
VAPORGROW_CAMERA_DB=/var/lib/vaporgrow/cameras.db
```

3. Create the database directory writable by the service account, outside static files. Without an override the file is cameras.db in the repository root. Keep this separate from the sensor database. Restart the application during a maintenance window. GET /api/cameras should return VL-001 with null capture fields.
4. Configure the [VaporLens sender](https://github.com/register76/vaporLens) after the receiver is available. Check for a current simulation frame within one minute of a successful upload. Confirm sensor selection, history and weather still refresh.

## Network boundaries

**Anyone who can reach the read endpoints can view the garden.** Restrict the application port to trusted clients. Use TLS for privacy. HMAC authenticates the sender but leaves image content visible over HTTP. Restrict POST to the camera network and configure any upload proxy for the 5 MiB limit and a request timeout.

For the Cloudflare Access dashboard, extend the protected Nginx read allowlist only for these paths. Preserve query strings and bypass edge caching. Keep uploads off the external route.

- GET /api/cameras
- GET /api/cameras/{id}/latest.jpg?captured_ms={timestamp}

Test denial from a signed-out client, denial of external POST and successful viewing after Access login. Verify the expanded image on desktop and mobile. Removing a key hides its frame but retains the stored row. Protect backups accordingly.

## Wire contract

POST /api/cameras/{id}/frames with Content-Type image/jpeg. IDs match [A-Z0-9-]{1,32}. Sign the exact bytes below using HMAC-SHA256 with the ASCII key string. Each LF is one newline.

```text
id + LF + X-Captured-Ms + LF + X-Camera-Mode + LF + JPEG bytes
```

X-Captured-Ms is a 13-digit UTC Unix time in milliseconds. X-Camera-Mode is simulation or live. X-Signature is the lowercase hexadecimal digest. Keep clocks synchronized. The server rejects timestamps over 60 seconds ahead, images above 13 MP or 4608 pixels per side, and payloads above 5 MiB. It decodes and re-encodes accepted JPEGs. Duplicate and older frames return HTTP 200 with updated=false. The timestamp on image GET prevents mixing a newer frame with older metadata.

The panel polls every minute. Current and stale describe last capture age on the viewer clock, not a heartbeat. Stale begins at 30 minutes. During outages the next successful scheduled upload restores freshness. Disable the sender first for rollback, then remove the camera configuration and restart the receiver.

## Optional physical camera archive

The receiver commits the latest frame to SQLite first. For authenticated live
uploads it can then store the same re-encoded JPEG on a dedicated Linux disk.
The camera retains the original. Simulation, malformed images and rejected
uploads never enter the archive. No database migration or sender change is
required. Archive files are private; only the separately authenticated Photo Album can serve historical stills.

Each file uses capture time in UTC, for example
`images/VL-001/2026/12/20/VL-001_1797777907608.jpg`. Older uploads can fill
gaps without replacing the dashboard frame. The first file for a camera and
millisecond wins. Workers serialize the space check and publish complete files
by hard link without overwriting an existing timestamp.

### Deployment

1. Mount a dedicated ext4 filesystem at `/var/lib/vaporgrow-media`. Keep the
   underlying mount point root-owned. On the mounted filesystem give the
   service account write access to `images`. Keep the directory outside the
   static web root. Verify the device and UUID before enabling the archive.

   ```sh
   findmnt -M /var/lib/vaporgrow-media -o SOURCE,UUID,FSTYPE,OPTIONS
   df -h /var/lib/vaporgrow-media
   ```

2. Add these lines to the service's protected environment file, substituting
   the verified filesystem UUID. Preserve all existing keys and database settings.

   ```ini
   VAPORGROW_ARCHIVE_UUID=<filesystem-uuid>
   VAPORGROW_ARCHIVE_MIN_FREE_MIB=2048
   ```

3. Restart the service. After the next live capture, check the journal and
   compare the filename timestamp with the camera API.

   ```sh
   sudo systemctl restart vaporgrow
   sudo journalctl -u vaporgrow --since "20 minutes ago" --no-pager | grep Archive
   find /var/lib/vaporgrow-media/images -name '*.jpg' | sort | tail
   curl -fsS http://localhost:8000/api/cameras
   curl -fsS http://localhost:8000/api/sensors
   ```

### Failure and recovery

Only enabled live requests add an `archive` field to the HTTP 200 response.
Values are `stored`, `duplicate` and `failed`. The existing `updated` flag
only describes the latest frame. A sender's upload acknowledgement alone
does not confirm archival. Check for “Archive stored”, “Archive duplicate”
or “Archive failed” in the service journal.

Each attempt checks the mounted device against /dev/disk/by-uuid, refuses
symlink directories and checks free space against the incoming JPEG plus
the reserve (default 2048 MiB). Missing media, incorrect UUID, invalid
reserve or I/O errors leave the latest frame available. Correct the fault
and verify the next upload. Failed frames require separate backfill from
the Pi. No automatic retry, deletion, retention or video encoding is included.
Monitor free space on the guest and host thin pool.

To disable archiving, remove both archive variables and restart vaporGROW.
Existing photographs remain on disk.

## Time-lapse playback for VL-001

Install the separate renderer from PR #23 first and generate a rolling movie.
On Linux, the panel under the latest image offers native controls, seeking and
MP4 download. It reads only movies with renderer metadata on the configured
archive UUID. The manual experiment and media directories stay private.
Capture times and generation time use the viewer's clock. Daily labels refer
to Tampa dates. Rolling footage is marked stale after two hours without a frame.
The catalog refreshes every five minutes without replacing playing video.

Keep the same access protection as the dashboard. Anyone with read access
to these routes can see historical footage. If the current nginx allowlist
only permits camera metadata and latest.jpg, add these locations within
the existing GET/HEAD-only server before any broader regex, retaining TLS
and access controls upstream. Do not expose the media directory.

```nginx
location = /api/cameras/VL-001/timelapse {
    proxy_pass http://127.0.0.1:8000;
}
location ~ "^/api/cameras/VL-001/timelapse/(rolling|[0-9]{4}-[0-9]{2}-[0-9]{2})\.mp4$" {
    proxy_buffering off;
    proxy_pass http://127.0.0.1:8000;
}
```

After deploying the web code and restarting VaporGrow, validate nginx -t
before reloading. GET /api/cameras/VL-001/timelapse returns rolling then up
to 30 recent daily entries with id, first, last, generated (UTC milliseconds)
and frames (count). Empty catalog hides the initial panel. GET or HEAD
/api/cameras/VL-001/timelapse/{id}.mp4?generated={generated} selects one
version. A replaced version returns 410. Refresh to load the new catalog.
Check a Range request for bytes=0-1 returns 206 and two bytes through the
proxy, then verify play, seek, date selection and download on desktop and
iPhone. Confirm live JPEG refresh still works. To roll back remove only these
locations and revert playback code. No archive changes required.

See [Photo Album](PHOTO_ALBUM.md) for the separate authenticated read-only
archive browser. The camera capture and time-lapse contracts are unchanged.
