"use strict";

const Journal = (() => {
    const spray = ["product", "dilution", "amount", "unit", "method"];
    const activities = {
        soil_preparation: ["Soil preparation", "method"],
        soil_test: ["Soil test", "lab", "sample_id", "method"],
        sowing: ["Seed sowing", "variety", "batch", "count"],
        transplanting: ["Transplanting", "batch", "position"],
        watering: ["Watering", "amount", "unit", "method"],
        fertilizer: ["Fertilizer", "product", "amount", "unit", "method"],
        pruning: ["Pruning", "material", "count", "reason"],
        fungicide: ["Fungicide", ...spray, "target_disease"],
        neem_oil: ["Neem oil", ...spray],
        growth_observation: ["Growth observation", "height", "height_unit"],
        harvest: ["Harvest", "amount", "unit", "count", "flavor"],
        note: ["General note"]
    };
    const label = key => key[0].toUpperCase() + key.slice(1).replaceAll("_", " ");
    const volume = ["mL", "L", "fl oz", "gal"];
    const mass = ["g", "kg", "oz", "lb"];
    function units(activity) {
        if (activity === "harvest") return mass;
        return activity === "fertilizer" ? [...mass, ...volume] : volume;
    }

    function local(instant, zone) {
        const format = new Intl.DateTimeFormat("en-US", {
            timeZone: zone, year: "numeric", month: "2-digit", day: "2-digit",
            hour: "2-digit", minute: "2-digit", hourCycle: "h23"
        });
        const p = Object.fromEntries(format.formatToParts(instant).map(x => [x.type, x.value]));
        return p.year + "-" + p.month + "-" + p.day + "T" + p.hour + ":" + p.minute;
    }

    function timestamp(day, time, zone) {
        if (!time) return null;
        // Check both Eastern offsets. Never silently shift skipped or repeated DST minutes.
        const wall = day + "T" + time;
        const candidates = ["-04:00", "-05:00"].map(offset => new Date(wall + offset))
            .filter(d => local(d, zone) === wall);
        if (candidates.length !== 1) throw Error("This Eastern time is skipped or repeated. Leave the time blank.");
        return candidates[0].toISOString();
    }

    function validate(details, notes) {
        if (!notes && !Object.keys(details).length) throw Error("Add a note or fill in an activity detail.");
        for (const [name, unit] of [["amount", "unit"], ["height", "height_unit"]]) {
            if ((name in details) !== (unit in details)) throw Error("Enter both a measurement and its unit.");
        }
        for (const name of ["height", "count", "amount"]) {
            if (name in details && !(Number.isFinite(details[name]) && details[name] > 0))
                throw Error("Measurements and counts must be positive.");
        }
        if ("count" in details && !Number.isSafeInteger(details.count)) throw Error("Use a whole number for count.");
    }

    async function api(route, body) {
        const options = {cache: "no-store", redirect: "error", signal: AbortSignal.timeout(15000)};
        if (body) Object.assign(options, {
            method: "POST", body: JSON.stringify(body),
            headers: {"Content-Type": "application/json", "X-VaporGrow-Journal": "1"}
        });
        const response = await fetch("/api/garden/" + route, options);
        if (!response.ok) {
            const messages = {
                401: "Sign in again in a separate tab, then retry.",
                403: "Journal access denied. Check your role.",
                404: "Journal entry unavailable.",
                409: "This request ID was already used. Check the history before logging again.",
                422: "Check the date, plant and activity details.",
                503: "Journal unavailable. Check the garden configuration or try again later."
            };
            const error = Error(messages[response.status] || "Journal request failed. Try again.");
            error.status = response.status;
            throw error;
        }
        return response.json();
    }

    function detailLines(details = {}) {
        return Object.entries(details).flatMap(([key, value]) => {
            if (key === "unit" || key === "height_unit" || value == null || value === "") return [];
            const unit = key === "amount" ? details.unit : key === "height" ? details.height_unit : "";
            return [label(key) + " · " + value + (unit ? " " + unit : "")];
        });
    }

    // Reflow pasted prose only for display. Keep paragraph breaks, headings and list items.
    function displayNotes(notes) {
        return notes.replace(/\r\n?/g, "\n").replace(
            /([^\s:])[ \t]*\n[ \t]*(?![ \t\n]|(?:[-*+•]|\d+[.)])\s)(?=\S)/g, "$1 ");
    }

    function preview(item) {
        return item.notes?.trim().replace(/\s+/g, " ") ||
            detailLines(item.details).join(" · ") || "View entry #" + item.id;
    }

    function linkedEntry(hash) {
        return /^#\/journal\?entry=([1-9][0-9]{0,18})$/.exec(hash)?.[1] || null;
    }

    function start() {
        const el = id => document.getElementById(id);
        const toggle = el("nav-toggle");
        const mobile = matchMedia("(max-width: 760px)");
        function menu(open) {
            toggle.setAttribute("aria-expanded", String(open));
            document.body.classList.toggle("nav-closed", !open);
            const action = mobile.matches ? (open ? "Close" : "More") : (open ? "Collapse" : "Expand");
            toggle.querySelector("span").textContent = action;
            toggle.title = action + " menu";
        }
        menu(!mobile.matches && innerWidth > 1000);
        mobile.onchange = () => menu(!mobile.matches);
        toggle.onclick = () => menu(toggle.getAttribute("aria-expanded") !== "true");
        document.querySelector(".section-nav").addEventListener("click", e => {
            if (mobile.matches && !toggle.contains(e.target)) menu(false);
        });
        const garden = el("garden");
        if (!garden) return;
        const config = JSON.parse(garden.dataset.targets);
        if (!config.seasons) return;
        const seasons = Object.entries(config.seasons);
        const plants = seasons.flatMap(([, s]) => Object.entries(s.plants));
        const names = new Map(plants.map(([name, id]) => [id, name]));
        const seasonName = id => seasons.find(([, s]) => s.id === id)?.[0] || "Bed only";
        const status = el("journal-status");
        const rows = el("journal-rows");
        const table = rows.closest("table");
        const more = el("journal-more");
        const log = el("log-event");
        const dialog = el("journal-dialog");
        const form = el("event-form");
        const activity = el("event-activity");
        const filters = document.querySelector(".journal-filters");
        const confirm = el("journal-confirm");
        const fields = el("event-fields");
        const save = el("event-save");
        const error = el("event-error");
        let user, cursor, generation = 0, pending, saving = false, shownLink = null;
        let photoPicker, editing;
        let chosen = seasons[0][1].id;
        let chosenPlant = "";
        let drafts = new Map();
        for (const id of ["garden-link", "journal-link", "journal", "album-link", "album"]) el(id).hidden = false;

        for (const prefix of ["filter", "event"]) {
            const season = el(prefix + "-season");
            if (prefix === "filter") {
                season.add(new Option("All seasons", ""));
                el("filter-activity").add(new Option("All activities", ""));
            }
            for (const [name, s] of seasons) season.add(new Option(name, s.id));
            for (const [key, [name]] of Object.entries(activities))
                el(prefix + "-activity").add(new Option(name, key));
            season.onchange = () => fillPlants(prefix);
            fillPlants(prefix);
        }
        function fillPlants(prefix) {
            const sid = Number(el(prefix + "-season").value);
            const target = el(prefix + "-plant");
            target.replaceChildren(new Option(prefix === "event" ? "Whole bed" : "All targets", ""));
            for (const [, s] of seasons) {
                if (!sid || sid === s.id)
                    for (const [code, id] of Object.entries(s.plants)) target.add(new Option(code, id));
            }
        }
        for (const select of garden.querySelectorAll("select[data-season]")) {
            const season = config.seasons[select.dataset.season];
            select.onchange = () => {
                chosen = season.id;
                chosenPlant = season.plants[select.value] || "";
                el("filter-season").value = chosen;
                fillPlants("filter");
                el("filter-plant").value = chosenPlant;
                if (user) load();
            };
        }
        const targetName = item => names.get(item.plant_id) || (item.plant_id ? "Plant #" + item.plant_id : "Whole bed");
        const entryTime = item => item.occurred_utc ? local(new Date(item.occurred_utc), item.timezone).slice(11) : "";

        function fullRecord(item, editable = false) {
            const record = document.createElement("div");
            record.className = "entry-record";
            const add = (tag, value) => {
                const element = document.createElement(tag);
                element.textContent = value;
                record.append(element);
            };
            const author = item.actor || (item.mine ? "You" : "");
            const header = document.createElement("div");
            header.className = "entry-header";
            const metadata = document.createElement("small");
            metadata.textContent = ["Entry #" + item.id, seasonName(item.season_id), targetName(item), entryTime(item),
                label(item.source), author].filter(Boolean).join(" · ");
            header.append(metadata);
            if (editable) {
                const edit = document.createElement("button");
                edit.type = "button";
                edit.textContent = "Edit entry";
                edit.onclick = () => openForm(item);
                header.append(edit);
            }
            record.append(header);
            for (const line of detailLines(item.details)) add("div", line);
            if (item.notes) add("p", displayNotes(item.notes));
            return record;
        }

        function render(item) {
            const tr = document.createElement("tr");
            tr.id = "entry-" + item.id;
            tr.className = "entry-summary";
            const cell = text => {
                const td = tr.insertCell();
                td.textContent = text;
                return td;
            };
            const activityName = activities[item.activity]?.[0] || item.activity;
            const date = entryTime(item);
            const toggle = document.createElement("button");
            toggle.type = "button";
            toggle.className = "entry-toggle";
            toggle.textContent = item.local_date;
            toggle.setAttribute("aria-label", item.local_date + " · " + activityName + " · Entry #" + item.id);
            const day = cell("");
            day.append(toggle);
            if (date) {
                const time = document.createElement("small");
                time.textContent = date;
                day.append(time);
            }
            cell(activityName);
            cell(targetName(item));
            const summary = document.createElement("span");
            summary.textContent = preview(item);
            const line = document.createElement("div");
            line.className = "entry-preview";
            line.append(summary);
            cell("").append(line);
            function showCount(count) {
                line.querySelector(".photo-count")?.remove();
                if (!Number.isInteger(count) || count < 1) return;
                const badge = document.createElement("span");
                badge.className = "photo-count";
                badge.setAttribute("role", "img");
                badge.title = count + (count === 1 ? " photo" : " photos");
                badge.setAttribute("aria-label", badge.title);
                const camera = document.querySelector("#camera-link svg");
                if (camera) badge.append(camera.cloneNode(true));
                badge.append(String(count));
                line.append(badge);
            }
            showCount(item.photo_count);
            cell(label(item.source));

            const detail = document.createElement("tr");
            detail.id = tr.id + "-details";
            detail.className = "entry-detail";
            detail.hidden = true;
            const body = detail.insertCell();
            body.colSpan = 5;
            const editable = item.source === "manual" && user.can_write &&
                (item.mine || user.role === "administrator");
            body.append(fullRecord(item, editable));
            if (item.version) {
                const history = document.createElement("details");
                const summary = document.createElement("summary");
                summary.textContent = "Revision history (" + item.version + ")";
                const list = document.createElement("div");
                history.append(summary, list);
                history.ontoggle = async () => {
                    if (!history.open || history.dataset.loaded) return;
                    history.dataset.loaded = "1";
                    list.textContent = "Loading…";
                    try {
                        const changes = await api("entries?revisions_for=" + item.id);
                        list.replaceChildren();
                        for (const change of changes) {
                            const heading = document.createElement("strong");
                            const old = change.previous;
                            heading.textContent = old.local_date + " · " + activities[old.activity][0] +
                                " · Replaced by " + change.editor + " on " +
                                local(new Date(change.edited_utc), config.timezone).replace("T", " ") + " ET";
                            list.append(heading, fullRecord(old));
                        }
                    } catch {
                        delete history.dataset.loaded;
                        list.textContent = "Could not load history. Close and reopen to retry.";
                    }
                };
                body.append(history);
            }
            toggle.setAttribute("aria-controls", detail.id);
            toggle.setAttribute("aria-expanded", "false");
            tr.onclick = () => {
                detail.hidden = !detail.hidden;
                if (!detail.hidden && user?.photos && typeof JournalPhotos !== "undefined" &&
                    !body.querySelector(".journal-photos")) {
                    body.append(JournalPhotos.gallery(item.id, user.can_write, showCount));
                }
                toggle.setAttribute("aria-expanded", String(!detail.hidden));
            };
            return [tr, detail];
        }

        async function load(next = false) {
            const ticket = ++generation;
            const linked = next ? null : linkedEntry(location.hash);
            if (!next) shownLink = linked;
            const params = new URLSearchParams({limit: "10", ...(next ? cursor : {})});
            for (const key of ["season", "plant", "activity", "source"]) {
                const value = el("filter-" + key).value;
                if (value) params.set(["season", "plant"].includes(key) ? key + "_id" : key, value);
            }
            if (!next) {
                rows.replaceChildren();
                table.hidden = true;
            }
            more.hidden = true;
            status.textContent = "Loading journal…";
            try {
                const page = linked ? {items: [await api("album/entries/" + linked)], next: null}
                    : await api("entries?" + params);
                if (ticket !== generation) return;
                rows.append(...page.items.flatMap(render));
                if (linked) {
                    rows.firstElementChild.click();
                    status.textContent = "Entry #" + linked + " · Select Journal in the menu to return to history.";
                }
                cursor = page.next;
                more.hidden = !cursor;
                table.hidden = !rows.children.length;
                if (!linked) status.textContent = !table.hidden ? "" : params.size > 1 ?
                    "No entries match these filters." : "No entries yet. Record the first bed activity when it happens.";
            } catch (e) {
                if (ticket !== generation) return;
                status.textContent = e.status ? e.message : "History unavailable. Check your login and refresh.";
                if ([401, 403].includes(e.status)) clearAccess();
                else more.hidden = !next;
            }
        }

        function clearAccess() {
            photoPicker?.label.remove();
            photoPicker = null;
            user = null;
            rows.replaceChildren();
            confirm.replaceChildren();
            el("journal-role").hidden = table.hidden = more.hidden = log.hidden = filters.hidden = true;
        }
        async function refresh() {
            const ticket = ++generation;
            clearAccess();
            status.textContent = "Checking journal access…";
            try {
                const me = await api("me");
                if (ticket !== generation) return;
                if (me.site_id !== config.site_id || me.bed_id !== config.bed_id) {
                    status.textContent = "Configured bed does not match this journal.";
                    return;
                }
                user = me;
                if (me.photos && me.can_write && typeof JournalPhotos !== "undefined") {
                    photoPicker = JournalPhotos.picker();
                    fields.append(photoPicker.label);
                }
                el("journal-role").textContent = me.email + " · " + label(me.role);
                el("journal-role").hidden = filters.hidden = false;
                log.hidden = !me.can_write;
                load();
            } catch (e) {
                if (ticket === generation) status.textContent = e.status ? e.message : "Journal unavailable. Check your login and refresh.";
            }
        }
        el("journal-refresh").onclick = refresh;
        more.onclick = () => load(true);
        window.addEventListener("vaporgrow:viewchange", () => {
            if (user && /^#\/journal(?:\?|$)/.test(location.hash) &&
                linkedEntry(location.hash) !== shownLink) load();
        });
        filters.onchange = () => {
            if (linkedEntry(location.hash)) history.replaceState(null, "", "#/journal");
            chosen = Number(el("filter-season").value) || seasons[0][1].id;
            chosenPlant = el("filter-plant").value;
            if (chosenPlant) chosen = seasons.find(([, s]) => Object.values(s.plants).includes(+chosenPlant))[1].id;
            load();
        };
        function details() {
            const box = el("event-details");
            box.replaceChildren();
            if (!drafts.has(activity.value)) {
                const group = [];
                for (const key of activities[activity.value].slice(1)) {
                    const field = document.createElement("label");
                    field.textContent = key === "amount" && ["fungicide", "neem_oil"].includes(activity.value)
                        ? "Applied volume" : label(key);
                    const isUnit = key.endsWith("unit");
                    const control = document.createElement(isUnit ? "select" : "input");
                    control.name = key;
                    if (isUnit) {
                        control.add(new Option("Choose unit", ""));
                        for (const unit of key === "unit" ? units(activity.value) : ["cm", "in"])
                            control.add(new Option(unit, unit));
                    } else if (["amount", "count", "height"].includes(key)) {
                        control.type = "number";
                        control.min = key === "count" ? "1" : "0";
                        control.step = key === "count" ? "1" : "any";
                        control.inputMode = key === "count" ? "numeric" : "decimal";
                    } else control.maxLength = 160;
                    field.append(control);
                    group.push(field);
                }
                drafts.set(activity.value, group);
            }
            box.append(...drafts.get(activity.value));
        }
        activity.onchange = details;
        log.onclick = () => openForm(null);
        function openForm(item) {
            if (!user?.can_write) return;
            form.reset();
            editing = item;
            el("event-heading").textContent = item ? "Edit entry #" + item.id : "Log event";
            save.textContent = item ? "Save changes" : "Save entry";
            if (photoPicker) photoPicker.label.hidden = Boolean(item);
            drafts.clear();
            pending = null;
            error.textContent = "";
            const season = el("event-season");
            const plant = el("event-plant");
            season.querySelector("[data-temporary]")?.remove();
            season.value = item ? item.season_id ?? "" : chosen;
            if (item && season.selectedIndex < 0) {
                const option = new Option(item.season_id ? "Season #" + item.season_id : "Bed only",
                    item.season_id ?? "", false, true);
                option.dataset.temporary = "1";
                season.add(option);
            }
            fillPlants("event");
            plant.value = item ? item.plant_id ?? "" : chosenPlant;
            if (item?.plant_id && plant.selectedIndex < 0)
                plant.add(new Option(targetName(item), item.plant_id, false, true));
            el("event-date").value = item?.local_date ?? local(new Date(), config.timezone).slice(0, 10);
            if (item) {
                activity.value = item.activity;
                el("event-time").value = entryTime(item);
                el("event-notes").value = item.notes;
            }
            details();
            if (item) {
                for (const input of el("event-details").querySelectorAll("[name]"))
                    input.value = item.details[input.name] ?? "";
            }
            dialog.showModal();
        }
        dialog.oncancel = e => { if (saving) e.preventDefault(); };
        el("event-cancel").onclick = () => dialog.close();

        function payload() {
            const data = {};
            for (const input of el("event-details").querySelectorAll("[name]")) {
                if (input.value.trim()) data[input.name] = input.type === "number" ? input.valueAsNumber : input.value.trim();
            }
            const notes = el("event-notes").value;
            validate(data, notes);
            const time = el("event-time").value;
            const day = el("event-date").value;
            return {
                site_id: config.site_id, bed_id: config.bed_id,
                ...(editing ? {entry_id: editing.id, version: editing.version || 0} : {}),
                season_id: Number(el("event-season").value) || null,
                plant_id: Number(el("event-plant").value) || null,
                activity: activity.value, local_date: day,
                occurred_utc: editing && editing.local_date === day && time === entryTime(editing)
                    ? editing.occurred_utc : timestamp(day, time, config.timezone),
                notes, details: data
            };
        }
        form.onsubmit = async e => {
            e.preventDefault();
            if (saving || !user?.can_write) return;
            let body;
            try { body = payload(); }
            catch (ex) { error.textContent = ex.message; return; }
            const files = editing ? [] : Array.from(photoPicker?.input.files || []);
            const invalid = files.map(file => JournalPhotos.problem(file)).find(Boolean);
            if (invalid || files.length > 12) {
                error.textContent = invalid || "Choose up to 12 photos.";
                return;
            }
            const signature = JSON.stringify(body);
            if (pending && pending.signature !== signature && pending.uncertain) {
                error.textContent = "The last save is unconfirmed. Retry unchanged or check history in another tab before starting a new entry.";
                return;
            }
            if (!pending || pending.signature !== signature)
                pending = {signature, id: crypto.randomUUID?.() ?? Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, "0")).join("")};
            error.textContent = "";
            saving = fields.disabled = save.disabled = el("event-cancel").disabled = true;
            save.textContent = "Saving…";
            try {
                const identity = await api("me");
                if (!identity.can_write || identity.email !== user.email ||
                    identity.site_id !== body.site_id || identity.bed_id !== body.bed_id) {
                    error.textContent = "Your access changed. Check your account before saving.";
                    return;
                }
                pending.uncertain = true;
                const saved = await api("entries", {...body, request_id: pending.id});
                if (!Number.isInteger(saved.id)) throw Error();
                const result = files.length ? await JournalPhotos.upload(saved.id, files, error) : "";
                error.textContent = "";
                dialog.close();
                confirm.replaceChildren();
                const receipt = document.createElement("details");
                const summary = document.createElement("summary");
                summary.textContent = "Saved entry #" + saved.id + " · " + activities[saved.activity][0] + " · " + saved.local_date;
                receipt.append(summary, fullRecord(saved));
                confirm.append(receipt);
                if (result) {
                    const notice = document.createElement("p");
                    notice.textContent = "Entry saved. " + result;
                    confirm.append(notice);
                }
                for (const control of filters.querySelectorAll("select")) control.value = "";
                fillPlants("filter");
                load();
                el("journal-heading").focus();
            } catch (ex) {
                if (ex.status === 422) pending.uncertain = false;
                if (editing && ex.status === 409) {
                    error.textContent = "This entry changed. Copy your changes, cancel and refresh before editing again.";
                    return;
                }
                error.textContent = ex.status ? ex.message : "Could not confirm save. Keep this form open and retry unchanged.";
            } finally {
                saving = fields.disabled = save.disabled = el("event-cancel").disabled = false;
                save.textContent = editing ? "Save changes" : "Save entry";
            }
        };
        refresh();
    }
    return {activities, local, timestamp, units, validate, preview, detailLines, displayNotes, linkedEntry, start};
})();
if (typeof module !== "undefined") module.exports = Journal;
else Journal.start();
