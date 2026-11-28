const charts = {};
let refreshing = false;

function createChart(id, label, color) {
    return new Chart(document.getElementById(id), {
        type: "line",
        data: {
            datasets: [{
                label: label,
                data: [],
                borderColor: color,
                borderWidth: 2,
                pointRadius: 0,
                spanGaps: 90000,
                tension: 0
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: false,
            scales: {
                x: {
                    type: "linear",
                    ticks: {
                        color: "#9ca3af",
                        maxTicksLimit: 6,
                        callback: value =>
                            new Date(value).toLocaleString([], {
                                month: "short",
                                day: "numeric",
                                hour: "numeric",
                                minute: "2-digit"
                            })
                    },
                    grid: {
                        color: "#304537"
                    }
                },
                y: {
                    ticks: {
                        color: "#9ca3af"
                    },
                    grid: {
                        color: "#304537"
                    }
                }
            },
            plugins: {
                legend: {
                    display: false
                },
                tooltip: {
                    callbacks: {
                        title: items =>
                            new Date(items[0].parsed.x)
                                .toLocaleString()
                    }
                }
            }
        }
    });
}

charts.temperature = createChart(
    "temperatureChart", "Temperature °F", "#4ade80"
);

charts.humidity = createChart(
    "humidityChart", "Humidity %", "#60a5fa"
);

charts.pressure = createChart(
    "pressureChart", "Pressure hPa", "#fbbf24"
);

function updateChart(chart, readings, field, hours) {

    chart.data.datasets[0].data = readings.map(r => ({
        x: Date.parse(r.timestamp),
        y: r[field]
    }));

    // Display individual measurements
    chart.data.datasets[0].pointRadius = 2;
    chart.data.datasets[0].pointHoverRadius = 4;

    chart.options.scales.x.min =
        Date.now() - hours * 3600000;

    chart.options.scales.x.max = Date.now();

    chart.update();
}

function updateSensorSelector(sensors) {
    const selector = document.getElementById("sensor");
    const selected = selector.value;

    selector.replaceChildren();

    sensors.forEach(sensor => {
        const option = document.createElement("option");

        option.value = sensor.sensor_id;
        option.textContent = sensor.sensor_id.toUpperCase();

        selector.appendChild(option);
    });

    if (sensors.some(s => s.sensor_id === selected)) {
        selector.value = selected;
    }
}

function clearMetrics() {
    ["temperature", "humidity", "pressure"].forEach(id => {
        document.getElementById(id).textContent = "--";
    });

    document.getElementById("updated").textContent =
        "Waiting for data...";
}

let refreshPending = false;

async function refreshDashboard() {
    if (refreshing) {
        refreshPending = true;
        return;
    }

    refreshing = true;

    const status = document.getElementById("status");
    const selector = document.getElementById("sensor");
    const hoursSelector = document.getElementById("hours");

    try {
        const sensorResponse = await fetch("/api/sensors");

        if (!sensorResponse.ok) {
            throw new Error("Sensor API request failed");
        }

        const sensors = await sensorResponse.json();

        updateSensorSelector(sensors);

        const sensorId = selector.value;
        const hours = Number(hoursSelector.value);

        const latest = sensors.find(
            s => s.sensor_id === sensorId
        );

        let readings = [];

        if (latest) {
            const historyResponse = await fetch(
                `/api/history?hours=${hours}` +
                `&sensor_id=${encodeURIComponent(sensorId)}`
            );

            if (!historyResponse.ok) {
                throw new Error("History API request failed");
            }

            readings = await historyResponse.json();
        }

        // Prevent stale results if selection changes
        // while an API request is in progress.
        if (selector.value !== sensorId ||
            Number(hoursSelector.value) !== hours) {
            refreshPending = true;
            return;
        }

        if (latest) {
            document.getElementById("temperature").textContent =
                latest.temperature_f.toFixed(1) + "°F";

            document.getElementById("humidity").textContent =
                latest.humidity.toFixed(1) + "%";

            document.getElementById("pressure").textContent =
                latest.pressure_hpa.toFixed(1);

            status.textContent = latest.online
                ? "● Online"
                : "● Offline / Stale";

            status.className = latest.online
                ? "online"
                : "offline";

            document.getElementById("updated").textContent =
                "Last reading: " +
                new Date(latest.timestamp).toLocaleString();

        } else {
            clearMetrics();
            status.textContent = "● No data";
            status.className = "offline";
        }

        // Configure chart gap threshold for selected sensor
        const reportingInterval =
            latest?.reporting_interval_seconds ?? 30;

        const gapThreshold =
            reportingInterval <= 30
            ? 90000
            : reportingInterval * 1.5 * 1000;

        Object.values(charts).forEach(chart => {
            chart.data.datasets.forEach(dataset => {
                dataset.spanGaps = gapThreshold;
            });
        });

        updateChart(charts.temperature, readings,
                    "temperature_f", hours);

        updateChart(charts.humidity, readings,
                    "humidity", hours);

        updateChart(charts.pressure, readings,
                    "pressure_hpa", hours);

    } catch (error) {
        clearMetrics();

        const hours = Number(hoursSelector.value);

        updateChart(charts.temperature, [],
                    "temperature_f", hours);

        updateChart(charts.humidity, [],
                    "humidity", hours);

        updateChart(charts.pressure, [],
                    "pressure_hpa", hours);

        status.textContent = "● Server unavailable";
        status.className = "offline";

        console.error(error);

    } finally {
        refreshing = false;

        if (refreshPending) {
            refreshPending = false;
            refreshDashboard();
        }
    }
}

document.getElementById("sensor").addEventListener(
    "change", refreshDashboard
);

document.getElementById("hours").addEventListener(
    "change", refreshDashboard
);

refreshDashboard();
setInterval(refreshDashboard, 30000);

