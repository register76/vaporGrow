"use strict";

function selectView(hash, available) {
    const requested = hash.replace(/^#\/?/, "").split("?")[0].replace(/-heading$/, "");
    return available.includes(requested) ? requested :
        available.includes("garden") ? "garden" : "overview";
}

function startViews() {
    const main = document.querySelector("main");
    const nav = document.querySelector(".section-nav");
    const pages = new Map();
    for (const link of nav.querySelectorAll('a[href^="#"]')) {
        const heading = document.getElementById(link.hash.slice(1));
        if (!heading) continue;
        const key = heading.id.replace(/-heading$/, "");
        pages.set(key, {link, heading, section: heading.closest("main > section")});
        link.href = "#/" + key;
        link.addEventListener("click", event => {
            if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button) return;
            event.preventDefault();
            navigate(key);
        });
    }
    let current;
    const dialog = document.getElementById("journal-dialog");
    const deviceDialog = document.getElementById("device-dialog");
    const albumDialog = document.getElementById("album-view");
    const calendarDialog = document.getElementById("calendar-dialog");

    function show(focus) {
        const available = [...pages.keys()].filter(key => !pages.get(key).link.hidden);
        const key = selectView(location.hash, available);
        if (key !== current) {
            if (current === "camera") {
                document.getElementById("movie-player").pause();
                document.getElementById("camera-view").close();
            }
            if (dialog.open && key !== "journal") dialog.close();
            if (deviceDialog?.open && key !== "devices") deviceDialog.close();
            if (albumDialog?.open && key !== "album") albumDialog.close();
            if (calendarDialog?.open && key !== "calendar") calendarDialog.close();
            current = key;
            for (const [id, page] of pages) {
                page.section.classList.toggle("active-view", id === key);
                if (id === key) page.link.setAttribute("aria-current", "page");
                else page.link.removeAttribute("aria-current");
            }
            main.classList.add("has-views");
            document.title = pages.get(key).link.title + " | VaporGrow";
            // Charts initially created in hidden containers need their visible dimensions.
            requestAnimationFrame(() => window.dispatchEvent(new Event("resize")));
        }
        if (focus) pages.get(key).heading.focus({preventScroll: true});
        window.scrollTo(0, 0);
        window.dispatchEvent(new Event("vaporgrow:viewchange"));
    }

    function navigate(key) {
        const hash = "#/" + key;
        if (location.hash !== hash) history.pushState(null, "", hash);
        show(true);
    }

    window.addEventListener("hashchange", () => show(true));
    // A direct camera link can arrive before the camera list resolves.
    const camera = document.getElementById("camera-link");
    new MutationObserver(() => {
        if ((current === "camera" && camera.hidden) ||
            (current !== "camera" && !camera.hidden && selectView(location.hash, [...pages.keys()]) === "camera"))
            show(false);
    }).observe(camera, {attributes: true, attributeFilter: ["hidden"]});
    show(false);
}

function deviceTime(ms) {
    const date = new Date(ms);
    return Number.isFinite(date.getTime()) ? date.toLocaleString() : "Unavailable";
}

function deviceInventory(group, items) {
    if (!items) return {summary: "Discovery unavailable. Retrying automatically.", rows: []};
    if (!items.length) return {summary: "No " + group + " found.", rows: []};
    if (group === "cameras") {
        return {
            summary: items.length + " detected",
            rows: items.map(camera => ({
                name: camera.id,
                status: camera.mode === "simulation" ? "Simulation" :
                    camera.mode === "live" ? "Physical camera" : "Unknown mode",
                fields: {"Last capture": camera.captured_ms ? deviceTime(camera.captured_ms) : "Waiting for first capture"}
            }))
        };
    }
    const online = items.filter(item => item.online === true).length;
    return {
        summary: online + " of " + items.length + " online",
        rows: items.map(sensor => {
            const seconds = sensor.reporting_interval_seconds;
            const interval = Number.isFinite(seconds) && seconds > 0
                ? (seconds % 60 === 0 ? seconds / 60 + " min" : seconds + " s") : "Unavailable";
            return {
                name: sensor.sensor_id.toUpperCase(),
                status: sensor.online === true ? "Online" : sensor.online === false ? "Offline" : "Unknown",
                fields: {
                    "Last reading": deviceTime(Date.parse(sensor.timestamp)),
                    "Report interval": interval,
                    "Temperature": Number.isFinite(sensor.temperature_f) ? sensor.temperature_f.toFixed(1) + " °F" : "Unavailable",
                    "Humidity": Number.isFinite(sensor.humidity) ? sensor.humidity.toFixed(1) + "%" : "Unavailable"
                }
            };
        })
    };
}

function renderDevices(group, items) {
    globalThis.deviceRegistry?.inventories.set(group, items);
    const {summary, rows} = deviceInventory(group, items);
    const message = document.getElementById(group + "-summary");
    if (message.textContent !== summary) message.textContent = summary;
    document.getElementById(group + "-list").replaceChildren(...rows.map((row, index) => {
        const card = document.createElement("article");
        card.className = "card";
        globalThis.deviceRegistry?.decorate(group, items[index], row, card);
        const title = document.createElement("h4");
        title.textContent = row.name;
        const status = document.createElement("small");
        status.textContent = row.status;
        if (row.status === "Online") status.className = "reporting";
        title.append(status);
        const details = document.createElement("dl");
        details.className = "overview-details";
        for (const [label, value] of Object.entries(row.fields)) {
            const field = document.createElement("div");
            const term = document.createElement("dt");
            term.textContent = label;
            const data = document.createElement("dd");
            data.textContent = value;
            field.append(term, data);
            details.append(field);
        }
        card.prepend(title, details);
        return card;
    }));
}

if (typeof module !== "undefined") module.exports = Object.assign(selectView, {deviceInventory});
else startViews();
