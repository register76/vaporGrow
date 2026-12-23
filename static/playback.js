(() => {
    const get = id => document.getElementById(id);
    const select = get("movie-choice");
    const player = get("movie-player");
    const status = get("movie-status");
    const base = "/api/cameras/VL-001/timelapse";
    let items = [];
    let current = "";

    function show() {
        const item = items.find(x => x.id === select.value);
        if (!item) return;
        const url = base + "/" + item.id + ".mp4?generated=" + item.generated;
        // Overnight, the newest archived capture may be newer than the final visible frame.
        const latest = item.daylight && Number.isSafeInteger(item.latest_capture)
            ? item.latest_capture : item.last;
        const stale = item.id === "rolling" && Date.now() - latest > 7200000;
        const date = ms => new Date(ms).toLocaleString();
        get("movie-details").textContent = (stale ? "Stale · " : "") +
            (item.daylight ? "Daylight only · " : "") + date(item.first) + " – " + date(item.last) + " · " + item.frames +
            " frames · Generated " + date(item.generated);
        if (url === current) return;
        current = url;
        status.textContent = "";
        player.src = url;
        get("movie-save").href = url;
        get("movie-save").download = "VL-001-" + item.id + ".mp4";
    }

    select.onchange = show;
    player.onerror = () => { status.textContent = "Video unavailable. Refresh to get the latest version."; };

    async function refresh() {
        const controller = new AbortController();
        const timeout = setTimeout(() => controller.abort(), 10000);
        try {
            const response = await fetch(base, {cache: "no-store", signal: controller.signal});
            if (!response.ok) throw Error();
            const data = await response.json();
            if (!Array.isArray(data) || !data.length || !data.every(x =>
                /^(rolling|\d{4}-\d{2}-\d{2})$/.test(x.id) &&
                [x.first, x.last, x.frames, x.generated].every(Number.isSafeInteger))) throw Error();
            if (current && !player.paused && !player.ended) return;
            const chosen = select.value;
            items = data;
            select.replaceChildren(...items.map(x => new Option(
                x.id === "rolling" ? "Last 24 hours" : x.id + " · Tampa", x.id)));
            select.value = items.some(x => x.id === chosen) ? chosen : items[0].id;
            get("movies").hidden = false;
            if (!player.error) status.textContent = "";
            show();
        } catch {
            if (current) status.textContent = "Update unavailable. Showing previous video details.";
        } finally {
            clearTimeout(timeout);
            setTimeout(refresh, 300000);
        }
    }
    refresh();
})();
