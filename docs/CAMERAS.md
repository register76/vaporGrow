# Garden camera integration

VaporGrow keeps one JPEG per camera in a separate SQLite database. The Pi retains its local archive. No camera credentials means an empty camera list, hidden panel and rejected uploads.

## Stage the VM first

1. Install the updated requirements.txt in the service environment. Pillow is required even when cameras are disabled. For development, install requirements-test.txt and run `python -m unittest discover -s tests -q` and `node --test tests/*.cjs` in an isolated checkout.
2. Generate a separate key per camera with `openssl rand -hex 32`. Transfer it privately. Keep secrets outside the repository, logs and screenshots. Supply these environment variables to the VaporGrow service through a protected systemd EnvironmentFile. Replace the placeholder with the 64 lowercase hex characters.

```ini
VAPORGROW_CAMERA_KEYS='{"VL-001":"REPLACE_WITH_KEY"}'
VAPORGROW_CAMERA_DB=/var/lib/vaporgrow/cameras.db
```

3. Create the database directory writable by the service account, outside static files. Without an override the file is cameras.db beside main.py. Keep this separate from the sensor database. Restart the application during a maintenance window. GET /api/cameras should return VL-001 with null capture fields.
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
