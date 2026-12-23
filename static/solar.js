(() => {
    const get = id => document.getElementById("solar-" + id);
    const duration = seconds => {
        const minutes = Math.round(seconds / 60);
        return Math.floor(minutes / 60) + "h " + minutes % 60 + "m";
    };

    async function refresh() {
        const controller = new AbortController();
        const timeout = setTimeout(() => controller.abort(), 10000);
        try {
            const response = await fetch("/api/solar", {cache: "no-store", signal: controller.signal});
            if (!response.ok) throw Error();
            const s = await response.json();
            if (![s.sunrise_ms, s.sunset_ms, s.daylight_seconds, s.change_seconds,
                s.elevation_deg, s.next_sunrise_ms, s.as_of_ms].every(Number.isFinite) ||
                !["Daylight", "Night", "Dawn", "Dusk"].includes(s.phase)) throw Error();
            const clock = new Intl.DateTimeFormat("en-US", {
                timeZone: s.timezone, hour: "numeric", minute: "2-digit"
            });
            get("rise").textContent = clock.format(s.sunrise_ms);
            get("set").textContent = clock.format(s.sunset_ms);
            get("duration").textContent = duration(s.daylight_seconds);
            const delta = s.change_seconds;
            get("change").textContent = delta === 0 ? "Unchanged" :
                Math.abs(delta) + " s " + (delta > 0 ? "longer" : "shorter");
            const remaining = (s.next_sunrise_ms - s.as_of_ms) / 1000;
            get("status").textContent = s.phase + " · Elevation " + s.elevation_deg +
                "° · Next sunrise in " + (remaining < 60 ? "under a minute" : duration(remaining));
            get("values").hidden = false;
        } catch {
            get("values").hidden = true;
            get("status").textContent = "Solar estimates unavailable. Retrying shortly.";
        } finally {
            clearTimeout(timeout);
            setTimeout(refresh, 60000);
        }
    }
    refresh();
})();
