# VL-001 time-lapse on VaporGrow

After setting up the dedicated ext4 archive per CAMERAS.md, check that register
can write timelapse/VL-001/rolling and timelapse/VL-001/daily under
/var/lib/vaporgrow-media. Requires Python 3.11+, zoneinfo, user xattrs,
FFmpeg with libx264 and ffprobe. Review the supplied service user and checkout path.
From the repository on the VM:

```bash
command -v ffmpeg ffprobe
sudo install -m 600 /dev/null /etc/vaporgrow-timelapse.env
sudo grep '^VAPORGROW_ARCHIVE_' /etc/vaporgrow-camera.env | sudo tee /etc/vaporgrow-timelapse.env
sudo install -m 644 systemd/vaporgrow-timelapse.* /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl start vaporgrow-timelapse.service
sudo journalctl -u vaporgrow-timelapse.service -n 20
sudo systemctl enable --now vaporgrow-timelapse.timer
systemctl list-timers vaporgrow-timelapse.timer
```

Keep UUID and reserve in sync with the archive. No camera credentials needed.
At 30 seconds past each hour, including Tampa midnight, build yesterday's
local calendar day once (23–25 hours) and replace rolling/latest.mp4
for the preceding 24 hours. Daily filenames use YYYY-MM-DD.mp4 in Tampa time.
Only yesterday is retried after downtime. Late arrivals do not revise finalized
days. Partial days are allowed. Each available frame gets 1/6 second, including
night and manual captures. Gaps are compressed. Fewer than two frames leaves
existing output alone. Verify 1080p H.264 and frame count with ffprobe.
Metadata is stored on each movie as user.vaporgrow JSON. Preserve xattrs on backup.

A separate process locks the output directory, checks mount identity and reserves
256 MiB of working headroom above the configured floor. Output cap 128 MiB per
movie. Monitor disk usage, including temporary files after interrupted runs.
Staging uses private .render-* directories inside each destination so atomic
publication never crosses systemd bind mounts. On upgrade reinstall the service
unit and run daemon-reload. Existing environment files need no changes.
No automatic deletion. Stop scheduling with
`sudo systemctl disable --now vaporgrow-timelapse.timer`. No web restart needed.

## Optional daylight-only rendering

The default `VAPORGROW_TIMELAPSE_MODE=all` keeps the original behavior.
To filter both rolling and future daily movies, edit the existing
`/etc/vaporgrow-timelapse.env` without replacing the archive settings. Add:

```ini
VAPORGROW_TIMELAPSE_MODE=daylight
```

Use the same optional [garden coordinates](SOLAR.md) in the renderer and web
service environments. Both default to Tampa. Restart the web app after the
code upgrade to load metadata support. Let the timer run or start
`sudo systemctl start vaporgrow-timelapse.service` for an immediate render.
Verify the rolling entry at /api/cameras/VL-001/timelapse and its dashboard label.

Each capture uses its own Eastern date and the interval from sunrise inclusive
to sunset exclusive. This applies to manual frames too. The archive and
camera schedule remain unchanged. Filtered entries include daylight=true
and latest_capture (UTC milliseconds of the newest source frame in the window,
including night). The two-hour stale check uses that timestamp. First and last
still describe visible frames. With fewer than two eligible frames the previous
movie and its metadata stay in place. Invalid settings fail the render.

Remove the setting or use all to resume full-day rendering. Finalized daily
movies retain the mode used to create them. This setting selects one output
per period and does not provide parallel versions.
