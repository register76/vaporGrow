# Garden journal photos

Expand an entry and choose Add photos. Selecting files there starts the upload immediately. For a new entry, select files in Log event before saving. The journal saves text first. If a transfer fails, expand the saved entry and select the same files again. Byte-identical uploads to that entry are deduplicated. Open a thumbnail for a larger view. Viewers can read photos. Gardeners and administrators can attach photos to any entry in their configured bed.

Use the phone's camera or library if the system picker offers it. Use HEIC/HEIF stills, JPEG, PNG or static WebP, up to 12 MiB and 26 megapixels each, with 12 per entry. Install the pinned pillow-heif wheel from requirements.txt before restarting the service. HEIF collections and multi-picture JPEGs use the primary still only. Motion, depth and auxiliary layers are discarded. Resize large originals before uploading. Camera dates use the EXIF original wall clock when available, without assuming a timezone. A missing date stays unknown. The server corrects orientation, strips metadata and keeps a JPEG up to 2560 pixels on its longest side and a 320 pixel thumbnail. Keep originals separately. This release has no delete or edit controls.

## Enable after deployment

Photo support defaults off. Confirm the existing media mount and backup coverage on the host before enabling. Example checks on the VM:

```sh
findmnt -M /var/lib/vaporgrow-media -o TARGET,SOURCE,UUID,FSTYPE
df -h /var/lib/vaporgrow-media
systemctl show vaporgrow -p User
```

Verify that the service's existing VAPORGROW_ARCHIVE_UUID matches that filesystem. Use the filesystem UUID, not the Proxmox backup drive UUID. Stop if the mount or UUID differs. Only then create the dedicated directory on the mounted disk, using the service account (register on the current VM).

```sh
sudo install -d -m 700 -o register -g register /var/lib/vaporgrow-media/journal
```

Back up the active Nginx site outside sites-enabled. Add this one POST exception to the existing vg_method_ok map. Retain the exact entries POST exception, GET/HEAD rule, and default deny.

```nginx
~^POST:/api/garden/entries/[1-9][0-9]*/photos$ 1;
```

Add these locations inside the existing grow server. Keep proxy headers inherited, Access enabled, and the catch-all deny. Never expose the media folder as a static alias.

```nginx
location ~ ^/api/garden/entries/[1-9][0-9]*/photos$ {
    client_max_body_size 12m;
    proxy_cache off;
    proxy_pass http://127.0.0.1:8000;
}
location ~ "^/api/garden/entries/[1-9][0-9]*/photos/[a-f0-9]{64}/(thumb|image)$" {
    proxy_cache off;
    proxy_pass http://127.0.0.1:8000;
}
```

Run sudo nginx -t before reloading. Verify unsigned GET and POST to /api/garden/entries/1/photos return 401 through loopback Nginx, and POST /api/readings remains 405. Set the following in a new vaporgrow.service drop-in, preserving existing settings, then daemon-reload and restart vaporgrow.

```ini
[Service]
Environment=VAPORGROW_JOURNAL_PHOTOS=1
```

The app requires both variables. It verifies the mount on access and respects VAPORGROW_ARCHIVE_MIN_FREE_MIB (default 2048). The camera archive and journal use distinct directories. Exclude journal from camera retention and cleanup. On an isolated copy, test viewer restrictions, retries, full storage, failed uploads and mobile layout. In production use a real garden photo, refresh and open it from a second device.

## Back up and restore together

On vaporcore inspect qm config 105 and the successful nightly vzdump task log. Confirm both the OS disk holding vaporgrow.db and the disk mounted at /var/lib/vaporgrow-media were included. Check the log from a job after the first photo. For separate file backups stop writers and capture a consistent SQLite snapshot and the entire journal directory including .thumb files. Protect these private files with the same access controls as the journal. Photo folders are keyed to the entry's original identity. Never renumber entries or rebuild them from notes.

Restore both disks from the same generation in an isolated VM. Verify the media mount and UUID before starting the service, then check the expected entry's thumbnail and full image through authenticated access. Record the result. No cloud copy is configured here.

To disable, remove only the photos drop-in, daemon-reload, restart the service and restore the previous Nginx file after validation. Leave the journal directory intact. No database migration is required.

See [Photo Album](PHOTO_ALBUM.md) for browsing attachments across journal
entries. The existing attachment storage and upload contracts are unchanged.
