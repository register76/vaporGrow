"use strict";

const PhotoAlbum = (() => {
    const sourceName = id => id === "journal" ? "Journal" : id;
    const activityName = activity => activity ? activity.replaceAll("_", " ") : "photo";
    function imagePaths(item) {
        if (item.source === "journal" && Number.isSafeInteger(item.entry_id) && item.entry_id > 0) {
            const match = /^journal:([1-9][0-9]*):([a-f0-9]{64})$/.exec(item.id);
            if (match && match[1] === String(item.entry_id)) {
                const path = "/api/garden/entries/" + match[1] + "/photos/" + match[2];
                return {thumbnail: path + "/thumb", image: path + "/image",
                    entry: "#/journal?entry=" + match[1]};
            }
        } else {
            const match = /^camera:([A-Z0-9-]{1,32}):([0-9]{13})$/.exec(item.id);
            if (match && match[1] === item.source) {
                const path = "/api/garden/album/cameras/" + match[1] + "/" + match[2];
                return {thumbnail: path + "/thumb", image: path + "/image"};
            }
        }
        return null;
    }
    function dateDetails(item) {
        if (item.date_basis === "journal") return "Entry date · capture time unknown";
        const time = item.captured?.slice(11, 16) || "";
        return item.date_basis === "exif" ? time + " · camera clock, timezone unknown" :
            time + " · garden local time";
    }
    function query(filters, before) {
        const params = new URLSearchParams({mode: filters.mode, source: filters.source, limit: "48"});
        for (const key of ["start", "end", "season_id"])
            if (filters[key]) params.set(key, filters[key]);
        if (before) params.set("before", before);
        return params;
    }

    function start() {
        const el = id => document.getElementById(id);
        const section = el("album"), grid = el("album-grid"), dialog = el("album-view");
        const mode = el("album-mode"), source = el("album-source"), season = el("album-season");
        const from = el("album-start"), to = el("album-end"), more = el("album-more");
        const status = el("album-status"), warnings = el("album-warnings"), hint = el("album-hint");
        const image = el("album-photo"), error = el("album-photo-error"), entry = el("album-entry");
        const download = el("album-download"), previous = el("album-prev"), next = el("album-next");
        const groups = new Map(), ids = new Set();
        let items = [], cursor = null, generation = 0, controller, loading = false, loaded = false, index = -1;
        let touchStart = null;
        function controls() {
            previous.disabled = index <= 0;
            next.disabled = index < 0 || (index >= items.length - 1 && (!cursor || loading));
            el("album-position").textContent = index + 1 + " / " + items.length + (cursor ? "+" : "");
        }
        function filters() {
            return {mode: mode.value, source: source.value, season_id: season.value, start: from.value, end: to.value};
        }
        function fill(select, values, blankValue, blankName) {
            const value = select.value;
            select.replaceChildren(new Option(blankName, blankValue),
                ...values.map(item => new Option(item.name, String(item.id))));
            select.value = values.some(item => String(item.id) === value) ? value : blankValue;
        }
        function labelDate(day) {
            // Explicit calendar date, independent of the viewer's browser timezone.
            return new Date(day + "T12:00:00Z").toLocaleDateString(undefined, {
                weekday: "long", year: "numeric", month: "long", day: "numeric", timeZone: "UTC"
            });
        }
        function render(item, paths) {
            let group = groups.get(item.day);
            if (!group) {
                const container = document.createElement("div");
                container.className = "album-day";
                const heading = document.createElement("h3");
                heading.textContent = labelDate(item.day);
                group = document.createElement("div");
                group.className = "album-tiles";
                groups.set(item.day, group);
                container.append(heading, group);
                grid.append(container);
            }
            const idx = items.length - 1;
            const button = document.createElement("button");
            button.type = "button";
            button.className = "album-tile";
            const media = document.createElement("div");
            media.className = "album-tile-media";
            const thumb = document.createElement("img");
            thumb.alt = "";
            thumb.loading = "lazy";
            thumb.decoding = "async";
            thumb.onerror = () => {
                thumb.hidden = true;
                const unavailable = document.createElement("span");
                unavailable.textContent = "Thumbnail unavailable";
                media.append(unavailable);
            };
            thumb.src = paths.thumbnail;
            media.append(thumb);
            const meta = document.createElement("div");
            meta.className = "album-tile-meta";
            const title = document.createElement("strong");
            title.textContent = item.source === "journal" ? "Journal · " + activityName(item.activity) : sourceName(item.source);
            const details = document.createElement("small");
            details.textContent = dateDetails(item);
            meta.append(title, details);
            button.append(media, meta);
            button.setAttribute("aria-label", "Open " + title.textContent + " · " + item.day + " · " + details.textContent);
            button.onclick = () => show(idx);
            group.append(button);
        }
        function show(idx) {
            const item = items[idx];
            if (!item) return;
            index = idx;
            el("album-photo-title").textContent = sourceName(item.source) + " · " + labelDate(item.day);
            el("album-photo-details").textContent = dateDetails(item) + (item.entry_id ? " · Entry #" + item.entry_id : "");
            error.hidden = true;
            image.hidden = false;
            image.alt = sourceName(item.source) + " photo · " + item.day;
            image.src = item.paths.image;
            download.href = item.paths.image;
            download.download = item.id.replaceAll(":", "-") + ".jpg";
            download.hidden = false;
            entry.hidden = !item.paths.entry;
            if (item.paths.entry) entry.href = item.paths.entry;
            else entry.removeAttribute("href");
            controls();
            if (!dialog.open) dialog.showModal();
        }
        image.onerror = () => { image.hidden = true; error.hidden = false; download.hidden = true; };
        entry.onclick = () => dialog.close();
        el("album-close").onclick = () => dialog.close();
        previous.onclick = () => show(index - 1);
        next.onclick = async () => {
            if (index < items.length - 1) show(index + 1);
            else if (cursor && !loading) {
                const old = index, ticket = generation;
                await load(true);
                if (dialog.open && index === old && generation === ticket + 1) show(old + 1);
            }
        };
        dialog.addEventListener("keydown", event => {
            if (event.key === "ArrowLeft" && !previous.disabled) {
                event.preventDefault(); previous.click();
            } else if (event.key === "ArrowRight" && !next.disabled) {
                event.preventDefault(); next.click();
            }
        });
        image.addEventListener("touchstart", event => {
            const touch = event.changedTouches[0];
            touchStart = [touch.clientX, touch.clientY];
        }, {passive: true});
        image.addEventListener("touchend", event => {
            if (!touchStart) return;
            const touch = event.changedTouches[0];
            const dx = touch.clientX - touchStart[0], dy = touch.clientY - touchStart[1];
            touchStart = null;
            if (Math.abs(dx) > 60 && Math.abs(dx) > Math.abs(dy) * 1.5) {
                if (dx < 0 && !next.disabled) next.click();
                if (dx > 0 && !previous.disabled) previous.click();
            }
        }, {passive: true});
        image.addEventListener("touchcancel", () => { touchStart = null; });
        dialog.addEventListener("close", () => {
            index = -1; image.removeAttribute("src"); touchStart = null;
        });

        async function load(append = false) {
            const ticket = ++generation;
            controller?.abort();
            controller = new AbortController();
            const request = controller;
            if (!append) {
                if (dialog.open) dialog.close();
                items = []; ids.clear(); groups.clear(); grid.replaceChildren(); cursor = null;
            }
            more.hidden = true;
            warnings.textContent = "";
            const f = filters();
            hint.textContent = f.mode === "highlights" ?
                "All journal photos and one camera frame per day, closest to local noon." :
                "All available journal photos and archived camera captures.";
            if (f.season_id) hint.textContent += " Season filtering includes journal photos only.";
            if (f.start && f.end && f.start > f.end) {
                status.textContent = "The start date must be on or before the end date.";
                loading = false;
                return;
            }
            loading = true;
            controls();
            status.textContent = "Loading photos…";
            const timer = setTimeout(() => request.abort(), 30000);
            try {
                const response = await fetch("/api/garden/album?" + query(f, append ? cursor : null), {
                    cache: "no-store", redirect: "error", signal: request.signal
                });
                if (!response.ok) {
                    const messages = {401: "Sign in again to view the album.", 403: "Album access denied.",
                        422: "Check the album filters.", 503: "Album storage or garden configuration unavailable."};
                    const ex = Error(messages[response.status] || "Album unavailable. Try refreshing.");
                    ex.status = response.status;
                    throw ex;
                }
                const page = await response.json();
                if (ticket !== generation) return;
                if (!append) {
                    fill(source, page.sources, "all", "All sources");
                    fill(season, page.seasons, "", "All seasons");
                }
                for (const item of page.items) {
                    const paths = imagePaths(item);
                    if (!paths || ids.has(item.id)) continue;
                    ids.add(item.id);
                    items.push({...item, paths});
                    render(item, paths);
                }
                cursor = page.next;
                loaded = true;
                warnings.textContent = page.warnings.join(" ");
                status.textContent = items.length ? items.length + " loaded" + (cursor ? " · more available" : "") :
                    (page.warnings.length ? "No photos available from accessible sources." : "No photos match these filters.");
            } catch (ex) {
                if (ticket !== generation) return;
                if ([401, 403].includes(ex.status)) {
                    if (dialog.open) dialog.close();
                    items = []; ids.clear(); groups.clear(); grid.replaceChildren(); cursor = null;
                }
                status.textContent = ex.status ? ex.message : "Album unavailable. Try refreshing.";
            } finally {
                clearTimeout(timer);
                if (ticket === generation) {
                    loading = false;
                    more.hidden = !cursor;
                    controls();
                }
            }
        }
        el("album-refresh").onclick = () => load();
        more.onclick = () => load(true);
        el("album-clear").onclick = () => {
            mode.value = "highlights"; source.value = "all"; season.value = from.value = to.value = "";
            load();
        };
        season.onchange = () => { if (season.value) source.value = "journal"; load(); };
        source.onchange = () => { if (source.value !== "journal") season.value = ""; load(); };
        mode.onchange = from.onchange = to.onchange = () => load();
        window.addEventListener("vaporgrow:viewchange", () => {
            if (section.classList.contains("active-view") && !loaded && !loading) load();
        });
    }
    return {imagePaths, dateDetails, query, start};
})();
if (typeof module !== "undefined") module.exports = PhotoAlbum;
else PhotoAlbum.start();
