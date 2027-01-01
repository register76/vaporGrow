"use strict";

function captureStatus(stamp, interval, now = Date.now()) {
    if (!stamp) return "Waiting for first capture";
    if (!Number.isFinite(stamp) || stamp > now) return "Unknown";
    return now - stamp < interval * 3000 ? "Current" : "Stale";
}

function startRegistry() {
    const endpoint = "/api/garden/devices";
    const dialog = document.getElementById("device-dialog");
    const form = document.getElementById("device-form");
    const message = document.getElementById("device-message");
    const error = document.getElementById("device-error");
    const submit = document.getElementById("device-save");
    const profiles = new Map();
    const inventories = new Map();
    const key = (kind, id) => kind + ":" + id;
    let admin = false;
    let editing;
    let busy = false;
    let loading = false;

    function redraw() {
        for (const [group, items] of inventories) renderDevices(group, items);
    }

    async function load() {
        if (loading || busy || dialog.open) return;
        loading = true;
        try {
            const response = await fetch(endpoint, {cache: "no-store", redirect: "error",
                signal: AbortSignal.timeout(12000)});
            if (!response.ok) throw Error();
            const data = await response.json();
            profiles.clear();
            for (const item of data.items) profiles.set(key(item.kind, item.device_id), item);
            admin = data.admin === true;
            message.textContent = "";
        } catch {
            profiles.clear();
            admin = false;
            message.textContent = "Device profiles unavailable. Showing discovery data only.";
        } finally {
            loading = false;
            redraw();
        }
    }

    function decorate(group, item, row, card) {
        const id = group === "stations" ? item.sensor_id : item.id;
        const profile = profiles.get(key(group, id)) ?? {
            kind: group, device_id: id, version: 0, lifecycle: item.lifecycle || "operational",
            interval: item.reporting_interval_seconds || 600
        };
        if (group === "stations" && Number.isFinite(item.age_seconds) && item.age_seconds >= 0) {
            const age = Math.round(item.age_seconds);
            row.fields["Reading age"] = age < 60 ? age + " s" : Math.floor(age / 60) + " min";
        }
        if (profile.name) row.name = profile.name + " · " + row.name;
        const state = profile.lifecycle;
        const extra = {Lifecycle: state[0].toUpperCase() + state.slice(1)};
        if (group === "cameras") {
            extra["Capture status"] = captureStatus(item.captured_ms, profile.interval);
            extra["Expected interval"] = profile.interval + " s";
        }
        for (const [field, label] of Object.entries({location: "Location", model: "Hardware",
            revision: "Revision", firmware: "Firmware", commissioned: "Commissioned", retired: "Retired"})) {
            if (profile[field]) extra[label] = profile[field];
        }
        Object.assign(row.fields, extra);
        if (!admin) return;
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = "Edit device";
        button.setAttribute("aria-label", "Edit device " + id);
        button.onclick = () => {
            if (busy) return;
            if (loading) {
                message.textContent = "Refreshing profiles… Try again in a moment.";
                return;
            }
            editing = profile;
            form.reset();
            for (const field of form.elements) {
                if (field.name) field.value = profile[field.name] ?? "";
            }
            document.getElementById("device-heading").textContent = "Edit " + id;
            error.textContent = "";
            dialog.showModal();
        };
        card.append(button);
    }

    dialog.addEventListener("close", () => {
        editing = null;
        form.reset();
    });
    document.getElementById("device-cancel").onclick = () => dialog.close();
    dialog.oncancel = event => { if (busy) event.preventDefault(); };
    form.onsubmit = async event => {
        event.preventDefault();
        if (busy) return;
        const fields = Object.fromEntries(new FormData(form));
        fields.interval = Number(fields.interval);
        fields.commissioned ||= null;
        fields.retired ||= null;
        if (fields.retired && (fields.lifecycle !== "retired" || fields.retired < fields.commissioned)) {
            error.textContent = "Use a retirement date only for retired devices, on or after commissioning.";
            return;
        }
        busy = true;
        submit.disabled = true;
        document.getElementById("device-cancel").disabled = true;
        error.textContent = "Saving…";
        try {
            const response = await fetch(endpoint, {method: "POST", redirect: "error",
                headers: {"Content-Type": "application/json", "X-VaporGrow-Journal": "1"},
                signal: AbortSignal.timeout(15000), body: JSON.stringify({...editing, ...fields})});
            if (!response.ok) {
                error.textContent = ({
                    403: "Administrator access required.",
                    409: "Another edit was saved. Copy your changes, cancel and reload.",
                    422: "Check the field values and dates."
                })[response.status] || "Save failed. Check your access and try again.";
                return;
            }
            const saved = await response.json();
            profiles.set(key(saved.kind, saved.device_id), saved);
            dialog.close();
            message.textContent = "Saved " + saved.device_id + ".";
            redraw();
            globalThis.refreshDashboard?.();
        } catch {
            error.textContent = "Save unconfirmed. Reload to verify before retrying.";
        } finally {
            busy = false;
            submit.disabled = false;
            document.getElementById("device-cancel").disabled = false;
        }
    };
    load();
    setInterval(load, 60000);
    return {decorate, inventories, profile: (group, id) => profiles.get(key(group, id))};
}

if (typeof module !== "undefined") module.exports = {captureStatus};
else globalThis.deviceRegistry = startRegistry();
