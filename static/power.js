// Receipt windows match /api/power. Firmware age excludes HTTP transit time.
const powerPhases = [
    { key: "wifi_connected", label: "Wi-Fi connected", color: "#86efac" },
    { key: "sleep_entry", label: "Sleep entry", color: "#7dd3fc" }
];
const powerMetrics = [
    { key: "voltage_v", label: "Battery voltage", unit: "V", digits: 3 },
    { key: "current_ma", label: "Battery current", unit: "mA", digits: 2 },
    { key: "power_mw", label: "Calculated power", unit: "mW", digits: 2 }
];
const powerDirections = new Map([
    ["charging", "Charging"], ["discharging", "Discharging"], ["near_zero", "Near zero"]
]);

function powerSummary(rows, sensor, interval) {
    const reports = new Map();
    const phases = powerPhases.map(phase => ({ ...phase, samples: [] }));
    for (const row of rows) {
        const phase = phases.find(p => p.key === row?.phase);
        const received = Date.parse(row?.received_at);
        if (!phase || row.sensor_id !== sensor || !Number.isFinite(received) ||
            !Number.isInteger(row.reading_id) || !powerDirections.has(row.direction) ||
            !Number.isInteger(row.age_ms) || row.age_ms < 0 || row.age_ms > 900000 ||
            !powerMetrics.every(metric => Number.isFinite(row[metric.key]))) continue;
        const seen = reports.get(row.reading_id) ?? new Set();
        if (seen.has(row.phase)) continue;
        seen.add(row.phase);
        reports.set(row.reading_id, seen);
        phase.samples.push({ ...row, time: received - row.age_ms });
    }
    const gap = interval * 1500;
    let count = 0;
    for (const phase of phases) {
        const samples = phase.samples.sort((a, b) => a.time - b.time);
        count += samples.length;
        phase.gaps = samples.filter((s, i) => i && s.time - samples[i - 1].time > gap).length;
        phase.stats = powerMetrics.map(({ key }) => {
            if (!samples.length) return null;
            const values = samples.map(s => s[key]);
            return [Math.min(...values), values.reduce((a, b) => a + b, 0) / values.length,
                Math.max(...values)];
        });
    }
    const single = [...reports.values()].filter(set => set.size === 1).length;
    return { phases, count, single, ignored: rows.length - count, gap };
}

globalThis.powerPanel = (() => {
    const byId = id => document.getElementById(id);
    const range = byId("power-hours");
    const status = byId("power-status");
    const body = byId("power-body");
    const charts = [];
    let active, ChartClass, summary, chartsLoaded = false;

    function add(parent, tag, text) {
        const node = document.createElement(tag);
        node.textContent = text;
        parent.append(node);
        return node;
    }

    function card(phase) {
        const box = add(byId("power-cards"), "article", "");
        box.className = "card";
        box.style.setProperty("--phase", phase.color);
        add(box, "h3", phase.label);
        const last = phase.samples.at(-1);
        if (!last) {
            add(box, "p", "No samples in this range");
            return;
        }
        const stale = Date.now() - last.time > active.interval * 2000;
        const state = add(box, "strong", last.voltage_v.toFixed(3) + " V · " +
            powerDirections.get(last.direction));
        if (stale && !active.paused) state.className = "late";
        add(box, "div", last.current_ma.toFixed(2) + " mA  ·  " + last.power_mw.toFixed(2) + " mW");
        add(box, "small", (stale ? "Stale · " : "Latest · ") + new Date(last.time).toLocaleString());
        add(box, "small", phase.samples.length + " samples · " + phase.gaps + " gaps over " +
            summary.gap / 1000 + " s");
        const table = add(box, "table", "");
        table.setAttribute("aria-label", phase.label + " sample statistics");
        const header = table.insertRow();
        for (const label of ["Unit", "Min", "Avg", "Max"]) add(header, "th", label);
        powerMetrics.forEach(({ unit, digits }, i) => {
            const row = table.insertRow();
            add(row, "th", unit).scope = "row";
            for (const value of phase.stats[i]) add(row, "td", value.toFixed(digits));
        });
    }

    function plot() {
        if (!summary?.count) return;
        const note = byId("power-chart-status");
        note.textContent = chartsLoaded ? "" : "Loading charts…";
        if (!chartsLoaded) return;
        const ticks = new Intl.DateTimeFormat(undefined, active.hours > 24 ?
            { month: "short", day: "numeric" } : { hour: "numeric", minute: "2-digit" });
        const times = summary.phases.flatMap(phase => phase.samples.map(s => s.time));
        const start = Math.min(...times);
        const end = Math.max(...times);
        const pad = start === end ? active.interval * 1000 : 0;
        const bounds = { min: start - pad, max: end + pad };
        try {
            powerMetrics.forEach(({ key, label, unit }, i) => {
                const datasets = summary.phases.map(({ label, color, samples }, index) => ({
                    label, borderColor: color, backgroundColor: color, borderWidth: 1.6,
                    borderDash: index ? [5, 3] : [], pointRadius: samples.length > 100 ? 1 : 3,
                    spanGaps: summary.gap, data: samples.map(s => ({ x: s.time, y: s[key] }))
                }));
                if (charts[i]) {
                    charts[i].data.datasets = datasets;
                    Object.assign(charts[i].options.scales.x, bounds);
                    charts[i].update("none");
                    return;
                }
                const box = add(byId("power-plots"), "div", "");
                box.className = "card chart-card";
                add(box, "h3", label + " (" + unit + ")");
                const frame = add(box, "div", "");
                frame.className = "chart";
                const canvas = add(frame, "canvas", "");
                canvas.setAttribute("aria-label", label + " by phase");
                canvas.setAttribute("role", "img");
                const axis = { grid: { color: "#304537" }, ticks: { color: "#acbcb1" } };
                charts[i] = new ChartClass(canvas, {
                    type: "line", data: { datasets },
                    options: {
                        animation: false, maintainAspectRatio: false, parsing: false,
                        interaction: { mode: "nearest", intersect: false },
                        scales: {
                            x: { ...axis, ...bounds, type: "linear", ticks: { ...axis.ticks, maxTicksLimit: 6,
                                callback: value => ticks.format(value) } },
                            y: { ...axis }
                        },
                        plugins: {
                            legend: { labels: { color: "#edf4ef", boxWidth: 14 } },
                            tooltip: { callbacks: {
                                title: items => new Date(items[0].parsed.x).toLocaleString(),
                                label: item => item.dataset.label + " · " + item.parsed.y + " " + unit
                            } }
                        }
                    }
                });
            });
        } catch {
            clearCharts();
            note.textContent = "Power charts unavailable. Sample statistics are shown above.";
        }
    }

    function clearCharts() {
        for (const chart of charts.splice(0)) chart.destroy();
        byId("power-plots").replaceChildren();
    }

    async function refresh(sensor, interval, paused = active?.paused) {
        const hours = Number(range.value);
        if (sensor !== active?.sensor || hours !== active?.hours) {
            active?.request?.cancel();
            active = { sensor, hours };
            summary = null;
            clearCharts();
            body.hidden = true;
            status.className = "";
            status.textContent = sensor ? "Loading power samples…" : "Waiting for sensor";
        }
        active.paused = paused;
        if (!sensor || active.request) return;
        active.interval = Number.isFinite(interval) && interval > 0 ? interval : 300;
        const request = requestJson("/api/power?sensor_id=" + encodeURIComponent(sensor) +
            "&hours=" + hours, HISTORY_TIMEOUT, data => validateArray(data, () => true));
        active.request = request;
        const result = await request.result;
        if (active.request !== request) return;
        active.request = null;
        if (result.outcome === "success") {
            summary = powerSummary(result.data, sensor, active.interval);
            status.className = summary.ignored ? "late" : "";
            status.textContent = sensor + " · " + (summary.count ?
                summary.count + " samples · " + summary.single + " reports with only one phase" :
                "No usable power samples in this range.") +
                (summary.ignored ? " · " + summary.ignored + " rows ignored" : "");
        } else {
            status.className = "late";
            status.textContent = "Power refresh failed for " + sensor +
                (summary?.count ? ". Showing previously retrieved samples." : ".");
        }
        body.hidden = !summary?.count;
        byId("power-cards").replaceChildren();
        if (body.hidden) return clearCharts();
        summary.phases.forEach(card);
        plot();
    }

    range.addEventListener("change", () => refresh(active?.sensor, active?.interval));
    return { refresh, chartsReady(ctor) {
        ChartClass = ctor;
        chartsLoaded = true;
        plot();
    } };
})();
