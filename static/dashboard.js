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

    chart.options.scales.x.min =
        Date.now() - hours * 3600000;

    chart.options.scales.x.max = Date.now();

    chart.update();
}

async function refreshDashboard() {
    if (refreshing) return;
    refreshing = true;

    const status = document.getElementById("status");

    try {
        const hours = Number(
            document.getElementById("hours").value
        );

        const [historyResponse, latestResponse] =
            await Promise.all([
                fetch(`/api/history?hours=${hours}`),
                fetch("/api/readings")
            ]);

        if (!historyResponse.ok || !latestResponse.ok) {
            throw new Error("API request failed");
        }

        const readings = await historyResponse.json();
        const recent = await latestResponse.json();

        const latest = recent
            .filter(r => r.sensor_id === "vg-001" && r.id > 1)
            .sort((a, b) =>
                Date.parse(b.timestamp) - Date.parse(a.timestamp)
            )[0];

        if (latest) {
            document.getElementById("temperature").textContent =
                latest.temperature_f.toFixed(1) + "°F";

            document.getElementById("humidity").textContent =
                latest.humidity.toFixed(1) + "%";

            document.getElementById("pressure").textContent =
                latest.pressure_hpa.toFixed(1);

            const age = Date.now() - Date.parse(latest.timestamp);
            const online = age < 90000;

            status.textContent = online
                ? "● Online"
                : "● Offline / Stale";

            status.className = online ? "online" : "offline";

            document.getElementById("updated").textContent =
                "Last reading: " +
                new Date(latest.timestamp).toLocaleString();
        } else {
            status.textContent = "● No data";
            status.className = "offline";
        }

        updateChart(charts.temperature, readings,
                    "temperature_f", hours);

        updateChart(charts.humidity, readings,
                    "humidity", hours);

        updateChart(charts.pressure, readings,
                    "pressure_hpa", hours);

    } catch (error) {
        status.textContent = "● Server unavailable";
        status.className = "offline";
        console.error(error);
    } finally {
        refreshing = false;
    }
}

document.getElementById("hours").addEventListener(
    "change", refreshDashboard
);

refreshDashboard();
setInterval(refreshDashboard, 30000);
