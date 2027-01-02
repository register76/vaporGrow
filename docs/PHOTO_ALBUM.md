# Photo Album (read-only)

The Album view combines previously stored journal photo attachments and live
VaporLens archive JPEGs. It does not copy, move, delete, rename or alter the
archive, the journal or the latest-frame database. There is no schema
migration, new dependency, writer, retention policy or sender change.

## Browse

- Highlights shows every matching journal photo and the frame closest to
  garden-local noon per configured camera per day (ties favor the later
  capture). All photos includes every matching archived frame.
- Filter by source or inclusive From/To dates. The garden site's timezone
  determines the local date of UTC camera captures. A journal EXIF capture
  date is an unzoned original camera wall clock; when unknown, the entry
  date is used for grouping and is explicitly identified as a fallback.
- Journal season filters apply only to attached journal photos. Seasons
  currently have no calendar bounds; camera pictures are not silently
  assigned to a season. Filter cameras by dates instead.
- Open a tile to view its stored JPEG, use previous/next or swipe, download
  it, or open its associated journal entry. The journal link works even
  when the entry is outside the current journal page or filters.
- Load older photos to browse additional results. The catalog uses a
  date/time/identity keyset cursor; it is a live view, not an immutable
  snapshot. Refresh to discover newly uploaded or backfilled images.
- Simulation frames and unconfigured camera IDs are excluded. The current
  camera page and timelapse remain independent. A configured camera with
  no archive yet contributes no photos.
- An unavailable media source displays a warning rather than implying
  there are no images. Other accessible sources remain visible.

Journal thumbnails already stored by the journal are reused. Camera
thumbnails are derived on demand in memory from the existing validated
JPEG, at up to 320 pixels on its longest side. The full-size download is
the stored server JPEG, not necessarily the camera/phone's original file.

## API and scope

All routes are GET-only, under the existing GardenRoute guard. A verified
Cloudflare Access application assertion and a configured local garden role
are required, including for image bytes. Viewers can browse; gardeners and
administrators gain no new write permissions. Journal entries, attachment
paths and season choices are restricted to the configured garden scope.
Camera archives are installation-wide, restricted to configured camera
IDs, like the existing camera inventory; they are not assigned to beds.
No raw media directory is served; directory traversal rejects symlinks and nested mounts,
and the mount UUID is verified on each media access.

- `GET /api/garden/album?mode=highlights&source=all&limit=48`
  accepts `mode=highlights|all`, `source=all|journal|<configured-camera-id>`,
  optional ISO `start` and `end` dates, optional journal `season_id`,
  and `limit` from 1 through 100. Send the returned `next` string as
  the `before` parameter for subsequent pages with the same filters.
  Responses include `items`, `next`, `sources`, `seasons`, `timezone`
  and `warnings`. Each item identifies source, group day,
  capture date provenance and protected media URLs; journal items include
  their entry ID and activity.
- `GET /api/garden/album/cameras/{id}/{captured_ms}/thumb` or `/image`
  retrieves the archived camera JPEG in the selected size. The timestamp
  must match the existing 13-digit capture ID.
- `GET /api/garden/album/entries/{id}` retrieves an exact scoped journal
  entry using the same presentation and author-privacy rules as history.
- Journal images continue to use the existing authenticated journal
  attachment endpoints.

The catalog reads metadata only (not all image bytes), bounds page results
and skips impossible UTC date directories. It still enumerates matching
archive files on each request; a persistent index or cached thumbnails may
be worth evaluating if multi-year archives become slow. Use date filters
for large archives. The catalog is intentionally non-destructive.

## Deployment and acceptance

No new requirements or environment variables. Before deployment confirm the
current backup includes the system disk and the media volume, the UUID and
mount are unchanged, and the existing journal photo endpoints work. Keep
the verification and rollback steps for the current application release.

The Cloudflare-protected Nginx allowlist must include these **three new read
locations** in its existing grow server, ahead of any broader regex. Keep
its GET/HEAD method gate, existing POST exceptions and default deny. Do not
add a POST exception or a static alias to media.

```nginx
location = /api/garden/album {
    proxy_cache off;
    proxy_pass http://127.0.0.1:8000;
}
location ~ "^/api/garden/album/cameras/[A-Z0-9-]{1,32}/[0-9]{13}/(thumb|image)$" {
    proxy_cache off;
    proxy_pass http://127.0.0.1:8000;
}
location ~ ^/api/garden/album/entries/[1-9][0-9]*$ {
    proxy_cache off;
    proxy_pass http://127.0.0.1:8000;
}
```

Back up the existing proxy config outside sites-enabled, validate
`sudo nginx -t` before reload, and deploy/restart the application only with
owner approval. Preserve existing database and media settings.

Acceptance checks (after restart and proxy reload):

1. Confirm existing sensor, camera, journal and timelapse services and
   endpoints still work. Verify the next sensor reading and live camera upload.
2. Through loopback Nginx, unsigned GET requests to each new path must
   return 401 (using a syntactically valid camera timestamp and entry ID);
   POST must remain disallowed by the external method gate. Confirm signed-out
   access is denied through Cloudflare Access.
3. Sign in as viewer and administrator. Browse Album, switch Highlights/All
   photos, filter by a camera and date range, choose journal season, load
   older photos, open full image, download and follow the journal link.
   Check mobile layout, swipe and keyboard navigation. Confirm photographs
   are unchanged and an inaccessible journal entry cannot be viewed.
4. Check service logs, CPU response time for album requests and available
   guest/host media space. Record any operational performance limitations.

Rollback removes the three album proxy locations and reverts the application
code using the previous verified release. Keep both databases and the media
filesystem in place: the album does not change their contents.
