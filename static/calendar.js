"use strict";

const GardenCalendar = (() => {
    const min = "1900-01", max = "9998-12";
    const categories = {planting: "Planting", watering: "Watering", maintenance: "Maintenance",
        fertilizer: "Fertilizing", harvest: "Harvest", other: "Other", journal: "Journal"};
    const statusNames = {planned: "Planned", completed: "Completed", cancelled: "Cancelled"};

    // Authored outline glyphs in the dashboard's 24px icon style. All path
    // data is static; journal values select a known glyph or the note fallback.
    const activityIcons = Object.freeze({
        soil_preparation: "M15.5 3.5l2-2 4 4-2 2z M17.5 5.5L9 14 M7 12l5 5-3 3c-2 2-6 2-8 1-1-2-1-6 1-8z",
        soil_test: "M9 3h6 M10 3v7L4 19q-1 2 2 2h12q3 0 2-2l-6-9V3 M7 15h10 M10 18h.1 M14 17h.1",
        sowing: "M12 21v-9 M12 14C5 14 3 9 3 5c6 0 9 3 9 9 M12 10c0-5 4-7 9-7 0 5-3 8-9 8 M6 21h12",
        transplanting: "M7 14h10l-2 7H9z M5 14h14 M12 14V7 M12 10C6 10 5 6 5 3c5 0 7 3 7 7 M12 8c0-4 3-6 7-6 0 4-3 6-7 6",
        watering: "M12 2C9 7 5 11 5 15a7 7 0 0 0 14 0c0-4-4-8-7-13z M8 15a4 4 0 0 0 3 4",
        fertilizer: "M8 3h8l-1 4 3 4 2 10H4l2-10 3-4z M9 7h6 M12 11v6 M9 14h6",
        pruning: "M6 4a3 3 0 1 0 0 6 3 3 0 0 0 0-6z M6 14a3 3 0 1 0 0 6 3 3 0 0 0 0-6z M8 9l12 12 M8 15L20 3 M12 12h.1",
        fungicide: "M12 2l8 3v6c0 5-3 8-8 11-5-3-8-6-8-11V5z M8 10h8 M12 6v8",
        neem_oil: "M4 20l8-8 M5 17C0 8 9 3 19 3c0 6-3 10-7 12 M17 11c-2 3-4 5-4 7a4 4 0 0 0 8 0c0-2-2-4-4-7z",
        growth_observation: "M5 3h8v18H5z M9 6h4 M10 10h3 M9 14h4 M10 18h3 M17 17V5 M15 7l2-2 2 2",
        harvest: "M3 10h18l-2 10H5z M7 10l5-7 5 7 M8 13v4 M12 13v4 M16 13v4",
        note: "M6 3h9l4 4v14H6z M15 3v5h4 M9 12h7 M9 16h7"
    });

    function journalIconPath(activity) {
        return typeof activity === "string" && Object.hasOwn(activityIcons, activity)
            ? activityIcons[activity] : activityIcons.note;
    }

    function journalIcon(activity, doc = document) {
        const ns = "http://www.w3.org/2000/svg";
        const icon = doc.createElementNS(ns, "svg");
        icon.setAttribute("class", "calendar-journal-icon");
        icon.setAttribute("viewBox", "0 0 24 24");
        icon.setAttribute("aria-hidden", "true");
        icon.setAttribute("focusable", "false");
        const path = doc.createElementNS(ns, "path");
        path.setAttribute("d", journalIconPath(activity));
        icon.append(path);
        return icon;
    }

    function gardenDay(instant, zone) {
        const parts = new Intl.DateTimeFormat("en-US", {timeZone: zone, year: "numeric",
            month: "2-digit", day: "2-digit"}).formatToParts(instant);
        const p = Object.fromEntries(parts.map(x => [x.type, x.value]));
        return p.year + "-" + p.month + "-" + p.day;
    }

    function shiftMonth(month, offset) {
        const [y, m] = month.split("-").map(Number);
        const date = new Date(Date.UTC(y, m - 1 + offset, 1));
        return date.toISOString().slice(0, 7);
    }

    function monthCells(month) {
        const [y, m] = month.split("-").map(Number);
        const lead = new Date(Date.UTC(y, m - 1, 1)).getUTCDay();
        const days = new Date(Date.UTC(y, m, 0)).getUTCDate();
        const total = Math.ceil((lead + days) / 7) * 7;
        return Array.from({length: total}, (_, i) => i < lead || i >= lead + days ? null :
            month + "-" + String(i - lead + 1).padStart(2, "0"));
    }

    function dayLabel(day) {
        return new Date(day + "T00:00:00Z").toLocaleDateString("en-US",
            {weekday: "long", month: "long", day: "numeric", year: "numeric", timeZone: "UTC"});
    }

    function groupItems(data) {
        const result = new Map();
        for (const [type, items, dateKey] of [["task", data.tasks, "due_date"], ["journal", data.entries, "local_date"]]) {
            for (const item of items) {
                const day = item[dateKey];
                if (day?.slice(0, 7) !== data.month) continue;
                if (!result.has(day)) result.set(day, []);
                result.get(day).push({type, item});
            }
        }
        return result;
    }

    function overdue(task, today) {
        return task.status === "planned" && task.due_date < today;
    }

    function activityName(activity) {
        return String(activity || "note").replaceAll("_", " ").replace(/^./, c => c.toUpperCase());
    }

    async function request(month, body) {
        const options = {cache: "no-store", redirect: "error", signal: AbortSignal.timeout(15000)};
        if (body) Object.assign(options, {method: "POST", body: JSON.stringify(body),
            headers: {"Content-Type": "application/json", "X-VaporGrow-Journal": "1"}});
        const route = "/api/garden/calendar" + (body ? "" : "?" + new URLSearchParams({month}));
        const response = await fetch(route, options);
        if (!response.ok) {
            const errors = {401: "Sign in again, then refresh.", 403: "Calendar access denied.",
                404: "Calendar task unavailable.", 409: "Task changed or was already saved. Cancel and refresh before editing.",
                422: "Check the task title, date and category.", 503: "Calendar unavailable. Ask the administrator to check setup."};
            const error = Error(errors[response.status] || "Calendar request failed. Try again.");
            error.status = response.status;
            throw error;
        }
        return response.json();
    }

    function start() {
        const el = id => document.getElementById(id), garden = el("garden");
        if (!garden) return;
        const config = JSON.parse(garden.dataset.targets);
        if (!config.seasons || !config.timezone) return;
        const section = el("calendar"), grid = el("calendar-grid"), add = el("calendar-add");
        const status = el("calendar-status"), events = el("calendar-events"), dialog = el("calendar-dialog");
        const form = el("calendar-form"), error = el("calendar-error"), fields = el("calendar-fields");
        const prev = el("calendar-prev"), next = el("calendar-next"), save = el("calendar-save");
        const cancel = el("calendar-cancel"), dayHeading = el("calendar-day");
        el("calendar-link").hidden = section.hidden = false;
        let today = gardenDay(new Date(), config.timezone), month = today.slice(0, 7), selected = today;
        let data = null, groups = new Map(), generation = 0, saving = false, draft = null;
        let active = false, buttons = [];
        const node = (tag, cls, text) => {
            const item = document.createElement(tag);
            if (cls) item.className = cls;
            if (text != null) item.textContent = text;
            return item;
        };
        const monthTitle = () => new Date(month + "-01T00:00:00Z").toLocaleDateString("en-US",
            {year: "numeric", month: "long", timeZone: "UTC"});
        const title = record => record.type === "task" ? record.item.title :
            "Journal · " + activityName(record.item.activity);
        const displayCategory = record => record.type === "journal" ? "journal" : record.item.category;

        function drawGrid() {
            el("calendar-month").textContent = monthTitle();
            prev.disabled = month <= min;
            next.disabled = month >= max;
            buttons = [];
            grid.replaceChildren(...monthCells(month).map(day => {
                if (!day) return node("div", "calendar-blank");
                const records = groups.get(day) || [];
                const button = node("button", "calendar-cell");
                button.type = "button";
                button.dataset.day = day;
                const previewNames = records.slice(0, 3).map(title).join("; ");
                button.setAttribute("aria-label", dayLabel(day) + (data ? ", " + records.length +
                    (records.length === 1 ? " activity" : " activities") +
                    (previewNames ? ": " + previewNames : "") +
                    (records.length > 3 ? "; " + (records.length - 3) + " more" : "") :
                    ", activity data unavailable"));
                button.setAttribute("aria-pressed", String(day === selected));
                if (day === today) button.setAttribute("aria-current", "date");
                const head = node("span", "calendar-cell-head");
                head.append(node("span", "calendar-number", Number(day.slice(-2))));
                if (records.length) head.append(node("span", "calendar-count", records.length));
                button.append(head);
                const previews = node("span", "calendar-previews");
                for (const record of records.slice(0, 3)) {
                    const item = record.item;
                    const chip = node("span", "calendar-chip");
                    chip.dataset.category = displayCategory(record);
                    if (record.type === "task") {
                        const marker = item.status === "completed" ? "✓ " :
                            item.status === "cancelled" ? "× " : overdue(item, today) ? "! " : "";
                        chip.textContent = marker + title(record);
                        chip.dataset.status = item.status;
                        chip.dataset.overdue = String(overdue(item, today));
                    } else {
                        chip.append(journalIcon(item.activity), node("span", "calendar-chip-label", activityName(item.activity)));
                        chip.title = title(record);
                    }
                    chip.setAttribute("aria-hidden", "true");
                    previews.append(chip);
                }
                if (records.length) button.append(previews);
                if (records.length > 3) button.append(node("span", "calendar-overflow", "+" + (records.length - 3) + " more"));
                button.onclick = () => {
                    selected = day;
                    for (const b of buttons) b.setAttribute("aria-pressed", String(b.dataset.day === day));
                    drawAgenda();
                    dayHeading.focus();
                };
                buttons.push(button);
                return button;
            }));
        }

        function drawAgenda() {
            dayHeading.textContent = dayLabel(selected);
            events.replaceChildren();
            add.hidden = !data?.can_write;
            if (!data) {
                events.append(node("p", "", "Calendar activities unavailable."));
                return;
            }
            const records = groups.get(selected) || [];
            if (!records.length) events.append(node("p", "", data.truncated ?
                "No displayed activities for this day. The month result is limited." : "No activities scheduled or recorded."));
            for (const record of records) {
                const item = record.item;
                const row = node("article", "calendar-event");
                const info = node("div", "calendar-event-info");
                info.dataset.category = displayCategory(record);
                const heading = node("strong", record.type === "journal" ? "calendar-journal-title" : "");
                if (record.type === "journal") {
                    heading.append(journalIcon(item.activity), node("span", "", title(record)));
                } else heading.textContent = title(record);
                info.append(heading);
                if (record.type === "task") {
                    const late = overdue(item, today);
                    const label = node("small", "", categories[item.category] + " · " +
                        (late ? "Overdue" : statusNames[item.status]));
                    label.dataset.overdue = String(late);
                    info.append(label);
                    if (item.notes) info.append(node("p", "", item.notes));
                    row.append(info);
                    if (data.can_write) {
                        const actions = node("div", "calendar-event-actions");
                        const edit = node("button", "", "Edit");
                        edit.type = "button";
                        edit.onclick = () => openTask(item);
                        actions.append(edit);
                        const action = item.status === "planned" ? "completed" : "planned";
                        const toggle = node("button", "", action === "completed" ? "✓ Complete" : "Reopen");
                        toggle.type = "button";
                        toggle.onclick = () => openTask(item, action);
                        actions.append(toggle);
                        row.append(actions);
                    }
                } else {
                    if (item.summary) info.append(node("p", "", item.summary));
                    const count = Number.isInteger(item.photo_count) && item.photo_count >= 0 ?
                        item.photo_count + (item.photo_count === 1 ? " photo" : " photos") : "Photo count unavailable";
                    info.append(node("small", "", count));
                    if (Number.isSafeInteger(item.id) && item.id > 0) {
                        const link = node("a", "", "Open journal entry");
                        link.href = "#/journal?entry=" + item.id;
                        info.append(link);
                    }
                    row.append(info);
                }
                events.append(row);
            }
            if (data.can_write) {
                const dayAdd = node("button", "", "+ Add task for this day");
                dayAdd.type = "button";
                dayAdd.onclick = () => openTask();
                events.append(dayAdd);
            }
        }

        async function load() {
            const id = ++generation, requested = month;
            data = null;
            groups = new Map();
            drawGrid();
            drawAgenda();
            status.textContent = "Loading calendar…";
            try {
                const result = await request(requested);
                if (id !== generation) return;
                if (result.month !== requested || !Array.isArray(result.tasks) ||
                    !Array.isArray(result.entries) || typeof result.can_write !== "boolean")
                    throw Error("Invalid calendar response.");
                data = result;
                today = result.today;
                groups = groupItems(result);
                const late = result.tasks.filter(item => overdue(item, today)).length;
                const open = result.tasks.filter(item => item.status === "planned").length;
                const done = result.tasks.filter(item => item.status === "completed").length;
                status.textContent = result.timezone + " · " + open + " planned · " + done +
                    " completed · " + late + " overdue" + (result.truncated ? " · Month limited to 1,000 items per source." : "");
                drawGrid();
                drawAgenda();
            } catch (err) {
                if (id !== generation) return;
                data = null;
                groups = new Map();
                status.textContent = err.status ? err.message : "Calendar could not load. Refresh to retry.";
                drawGrid();
                drawAgenda();
            }
        }

        function move(to, day) {
            if (to < min || to > max) return;
            if (dialog.open) return;
            month = to;
            selected = day || (today.slice(0, 7) === month ? today : month + "-01");
            load();
        }

        function openTask(item, newStatus) {
            if (!data?.can_write || saving || dialog.open) return;
            draft = item || {id: crypto.randomUUID(), version: null, due_date: selected,
                title: "", category: "other", notes: "", status: "planned"};
            el("calendar-task-heading").textContent = item ? "Edit task" : "Add task";
            el("calendar-title").value = draft.title;
            el("calendar-date").value = draft.due_date;
            el("calendar-category").value = draft.category;
            el("calendar-notes").value = draft.notes;
            el("calendar-task-status").value = newStatus || draft.status;
            error.textContent = "";
            save.textContent = newStatus === "completed" ? "Complete task" :
                newStatus === "planned" ? "Reopen task" : "Save task";
            dialog.showModal();
        }

        prev.onclick = () => move(shiftMonth(month, -1));
        next.onclick = () => move(shiftMonth(month, 1));
        el("calendar-today").onclick = () => {
            today = gardenDay(new Date(), config.timezone);
            move(today.slice(0, 7), today);
        };
        el("calendar-refresh").onclick = () => load();
        add.onclick = () => openTask();
        cancel.onclick = () => { if (!saving) dialog.close(); };
        dialog.addEventListener("cancel", event => { if (saving) event.preventDefault(); });
        form.onsubmit = async event => {
            event.preventDefault();
            if (saving || !draft || !data?.can_write) return;
            const body = {id: draft.id, version: draft.version, title: el("calendar-title").value.trim(),
                due_date: el("calendar-date").value, category: el("calendar-category").value,
                status: el("calendar-task-status").value, notes: el("calendar-notes").value};
            if (!body.title) { error.textContent = "Enter a task title."; return; }
            saving = fields.disabled = save.disabled = cancel.disabled = true;
            error.textContent = "Saving…";
            try {
                await request(month, body);
                dialog.close();
                draft = null;
                if (section.classList.contains("active-view")) move(body.due_date.slice(0, 7), body.due_date);
            } catch (err) {
                error.textContent = err.status ? err.message :
                    "Save not confirmed. Keep the form open and retry unchanged, or refresh before creating another task.";
            } finally {
                saving = fields.disabled = save.disabled = cancel.disabled = false;
            }
        };
        function viewChanged() {
            const visible = section.classList.contains("active-view");
            if (visible && !active) load();
            if (!visible && active) {
                generation++;
                data = null;
            }
            active = visible;
        }
        window.addEventListener("vaporgrow:viewchange", viewChanged);
        viewChanged();
    }

    return {monthCells, shiftMonth, gardenDay, groupItems, overdue, journalIconPath, journalIcon, start};
})();

if (typeof module !== "undefined") module.exports = GardenCalendar;
else GardenCalendar.start();
