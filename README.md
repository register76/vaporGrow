# 🌱 VaporGrow

**Environmental Monitoring, Weather Intelligence & Intelligent Garden Automation**

A VaporWare Labs engineering project.
[VG-CTRL-001 Rev A carrier board](hardware/VG-CTRL-001/RevA/) · KiCad project, fabrication files and assembly notes


![Version](https://img.shields.io/badge/version-v0.6--dev-green)
![Python](https://img.shields.io/badge/Python-3-blue)
![Platform](https://img.shields.io/badge/platform-Linux-orange)
![Tests](https://img.shields.io/badge/tests-335_passing-brightgreen)
![Status](https://img.shields.io/badge/status-Active_Development-brightgreen)

[ESP32 firmware · VaporGrow v0.6-dev sensor node](firmware/vaporgrow/README.md)

## Spring 2027 mission

> Grow three healthy Italian heirloom tomato plants and Genovese basil in a continuously monitored garden, documenting the complete growing season from seed to harvest using hardware and software developed by VaporWare Labs.

**VaporGrow and the garden come first.** When tasks compete, protect the planting window, keep the plants healthy and preserve the season's record. Start with manual watering and the equipment already working.

### Seasonal priorities

| Priority | Work | Next milestone |
|---|---|---|
| 1 | Prepare the 4 × 8 ft bed and start seeds | Sample the soil before amendments using the [soil chemistry plan](#soil-chemistry--planned). Start tomatoes in late December or early January. Select three plants for a February transplant if conditions permit. |
| 2 | Complete VaporGrow v0.6 outdoors | Assemble and test the sensor PCB when it arrives. Install the shielded station and verify solar operation and five-minute readings through day and night. |
| 3 | Establish the v0.7 soil baseline | Record lab results, calibrate soil moisture readings against manual observations and log rainfall and watering before recommending irrigation. |
| 4 | Document growth with vaporLENS | Start photos at sowing. Use Rev C where practical, keep a consistent view of the bed after transplanting and check daylight time-lapses weekly. |

The priorities guide engineering time. Begin the garden log on day one, even if the permanent station or camera is still on the bench. Record sowing, emergence, transplanting, flowering, fruit set and harvest dates, plus watering, amendments and any monitoring gaps. At harvest, pair photos and telemetry with yield and flavor notes.

### Supporting projects

- **vaporCORE** — Phase 1 browser-based Proxmox administration through Cloudflare Access is the next high-priority infrastructure task. Test remote access before extended travel.
- **vaporVAULT** — Keep nightly backups running and respond to failures. Defer new features and further recovery exercises for now.
- **vaporAI and automation** — Revisit photo analysis and irrigation control once field observations can be used to check their results. Defer enclosure redesigns unless the current hardware blocks monitoring.
- **vaporCHEF** — Celebrate the harvest with a tomato and basil pasta recipe.

## Overview

VaporGrow is a self-hosted environmental monitoring, weather intelligence,
and garden automation platform designed to collect, process, analyze,
and visualize environmental telemetry.

The platform combines low-power embedded sensors, atmospheric modeling,
environmental signal processing, a unified weather intelligence engine,
and a centralized web-based dashboard.

VaporGrow is being developed incrementally, beginning with environmental
monitoring and progressing toward intelligent, autonomous garden management.

The weather intelligence backend is operational and integrated into
the production API. Advanced dashboard integration is the next
software development milestone.

## Project Objectives

- Develop a modular environmental monitoring platform.
- Support distributed, low-power wireless sensor nodes.
- Transform raw environmental telemetry into actionable intelligence.
- Implement scientifically grounded atmospheric calculations.
- Characterize environmental signals and telemetry quality.
- Maintain historical environmental data.
- Enable intelligent irrigation and garden automation.
- Maintain independence from commercial cloud services.
- Emphasize reliability, maintainability, and automated software verification.

## System Architecture

```text
                   VaporGrow Sensor Network
                             |
                +------------+------------+
                |                         |
            ESP32 Node                Future Nodes
                |
             BME280
                |
           Wi-Fi / HTTP
                |
                v
     +---------------------------+
     |     Telemetry Ingestion   |
     |       FastAPI Server      |
     +-------------+-------------+
                   |
                   v
     +---------------------------+
     |       SQLite Storage      |
     |   Historical Telemetry    |
     +-------------+-------------+
                   |
                   v
     +---------------------------+
     |      Weather Service      |
     |   Telemetry Retrieval     |
     |   Sensor Configuration    |
     |      Report Caching       |
     +-------------+-------------+
                   |
                   v
     +---------------------------+
     |      Weather Engine       |
     |                           |
     |  Atmospheric Mathematics  |
     |  Weather Forecasting      |
     |  Environmental Risks      |
     |  Atmospheric Dynamics     |
     |  Harmonic Modeling        |
     |  Signal Processing        |
     |  Data Quality Assessment  |
     +-------------+-------------+
                   |
                   v
     +---------------------------+
     |         REST API          |
     +-------------+-------------+
                   |
                   v
     +---------------------------+
     |    Web-Based Dashboard    |
     +-------------+-------------+
                   |
                   v
                  User
```

The VaporGrow server is hosted on VaporCore, the VaporWare Labs
virtualized computing infrastructure.

## Current Capabilities

### Environmental Monitoring

- Temperature measurement
- Relative humidity measurement
- Atmospheric pressure measurement
- Historical telemetry storage
- Multiple sensor support
- Automatic sensor discovery
- Sensor health monitoring
- Configurable sensor reporting intervals
- Low-power sensor reporting support
- ESP32 deep-sleep operation
- Fault-tolerant sensor discovery

The current environmental sensor node reports measurements
approximately every five minutes.

### Atmospheric Thermodynamics

- Dew point calculation
- Dew point spread calculation
- Saturation vapor pressure
- Actual vapor pressure
- Vapor pressure deficit
- Sea-level pressure compensation

### Pressure Intelligence

- Least-squares pressure trend estimation
- Pressure tendency classification
- Multi-window pressure analysis
- Historical pressure change assessment
- Pressure window validation

Supported pressure analysis windows include:

| Window | Application |
|---|---|
| 1 hour | Short-term atmospheric changes |
| 3 hours | Weather forecasting |
| 6 hours | Intermediate pressure trends |
| 12 hours | Extended atmospheric trends |
| 24 hours | Daily atmospheric behavior |

### Weather Forecasting

- Zambretti weather forecasting
- Seasonal forecast adjustment
- Pressure tendency-based forecasting
- Sea-level pressure-based forecast inputs
- Forecast input validation

Forecasts are experimental and are intended for local
environmental research rather than safety-critical decisions.

### Environmental Risk Intelligence

- Condensation risk assessment
- Fog potential assessment
- Near-saturation detection
- Historical dew point spread analysis
- Saturation trend estimation
- Estimated time to saturation
- Prediction horizon limitations
- Rapid atmospheric change detection
- Atmospheric disturbance classification
- Potential frontal or outflow signatures

### Atmospheric Tide Modeling

The atmospheric tide subsystem implements harmonic regression
to characterize periodic atmospheric pressure variations.

Capabilities include:

- Diurnal atmospheric tide modeling
- Semidiurnal atmospheric tide modeling
- Simultaneous linear pressure trend estimation
- Householder QR least-squares regression
- Harmonic amplitude and phase characterization
- Atmospheric pressure compensation
- Statistical model fit assessment
- Comparison against linear pressure models

The minimum atmospheric tide model training duration is seven days.

Longer, consistent outdoor telemetry records are preferred for
scientific evaluation.

Atmospheric tide compensation remains disabled in operational
forecasting pending model validation.

### Environmental Signal Processing

The signal processing subsystem characterizes environmental
telemetry and evaluates measurement quality.

Implemented capabilities include:

- Sampling interval analysis
- Sampling jitter characterization
- Missing data and gap detection
- Uniform time-series resampling
- Data continuity assessment
- Contiguous signal extraction
- Conventional measurement variability estimation
- Robust measurement variability estimation
- Moving-average filtering
- Linear detrending
- Moving-average detrending
- Autocorrelation analysis
- Discrete Fourier transform
- Spectral peak detection
- Dominant oscillation detection
- Pearson correlation
- Cross-correlation and time-lag analysis
- Environmental correlation matrices
- Integrated telemetry quality assessment

Environmental signal analysis supports:

- Temperature
- Relative humidity
- Atmospheric pressure
- Dew point

Signal processing and atmospheric mathematics are implemented
using the Python standard library without requiring NumPy or SciPy.

### Unified Weather Intelligence Engine

The unified weather engine integrates the analytical subsystems
into a structured, versioned weather report.

The report contains ten analytical sections:

| Section | Responsibility |
|---|---|
| Current conditions | Latest validated environmental measurements |
| Thermodynamics | Derived atmospheric quantities |
| Pressure intelligence | Pressure trends and tendencies |
| Forecast | Experimental Zambretti forecast |
| Environmental risks | Fog and condensation potential |
| Atmospheric dynamics | Rapid environmental changes |
| Saturation prediction | Historical saturation trends |
| Atmospheric tides | Harmonic modeling and training status |
| Signal intelligence | Environmental signal characterization |
| Data quality | Telemetry and analytical capability assessment |

The engine provides:

- Centralized telemetry validation
- Sensor-specific analytical configuration
- Historical analysis window selection
- Observation freshness assessment
- Structured capability status reporting
- Graceful handling of insufficient data
- Experimental model identification
- Analysis warnings and diagnostics
- Deterministic analysis with explicit time inputs
- JSON-compatible weather reports

Current engine version: **0.1.0**

Current weather report schema version: **1.0.0**

### Weather Service

The weather service integrates the analytical engine with
the operational telemetry database.

Capabilities include:

- Read-only historical telemetry retrieval
- Sensor-specific report generation
- Configurable historical retrieval windows
- Sensor-specific reporting intervals
- Sensor elevation configuration
- Thread-safe report caching
- Time-to-live cache expiration
- Least-recently-used cache eviction
- Cache statistics
- Strict JSON serialization validation
- Controlled handling of database and telemetry errors

Default report cache configuration:

| Parameter | Value |
|---|---|
| Cache lifetime | 60 seconds |
| Maximum cached reports | 32 |
| Historical retrieval window | 30 days |

Reports containing analytical errors are not admitted to the cache.

### REST API

VaporGrow exposes environmental telemetry and weather intelligence
through a FastAPI application.

| Method | Endpoint | Description |
|---|---|---|
| POST | /api/readings | Submit environmental telemetry |
| GET | /api/readings | Retrieve recent telemetry |
| GET | /api/sensors | Discover sensors and sensor health |
| GET | /api/history | Retrieve historical sensor measurements |
| GET | /api/weather | Retrieve a unified weather intelligence report |
| GET | /dashboard | Access the web dashboard |
| GET | /docs | Interactive API documentation |

Example weather intelligence request:

```bash
curl "http://localhost:8000/api/weather?sensor_id=vg-001"
```

Example historical telemetry request:

```bash
curl "http://localhost:8000/api/history?hours=24&sensor_id=vg-001"
```

Weather reports distinguish analytical availability from
HTTP request success.

A successful HTTP response may contain partial, stale,
or insufficient-data analytical results.

### Web Dashboard

The sticky section navigation links to Overview, Atmosphere, Risks, Analytics,
Health, History, and Power in the same dashboard. Jumping to a section preserves the
selected sensor, history range, open diagnostic warnings, and current weather
report. At narrow widths, the navigation, correlation matrix, and pressure
trend table can scroll horizontally within their own regions. Use Tab to reach
these regions, Enter to follow section links, and the arrow keys to scroll a
focused table when it overflows. Long selected sensor IDs also appear in full
below the header controls.

Historical charts use [locally hosted Chart.js 4.4.9](static/vendor/chartjs/README.md).
The dashboard starts sensor discovery and schedules its 30-second telemetry and
60-second weather refreshes before requesting the chart script asynchronously.
While the script loads, the dashboard retains the latest historical result so
the charts can render it as soon as they initialize. Local dashboard assets and
APIs continue to work when external internet access is unavailable.

If the chart script fails, Historical Telemetry displays an availability
message while selection, historical data retrieval, weather intelligence, and
polling continue. A chart that fails during construction or a telemetry update
is hidden while the other charts remain available. Reload the page to try
loading or initializing the charts again.

Displayed measurements use quantity-specific precision. For example, temperature,
relative humidity, and station and sea-level pressure use one decimal. Pressure
rates, vapor pressure deficit, and Pearson coefficients use two. Observation age
uses one decimal when shown in minutes, historical spans use one decimal in
hours, and sample counts use locale-aware grouping. History tooltips show
measurements to one decimal and chart axes retain adaptive tick spacing.
Raw chart points, model outputs, and the specialized precision of tide
harmonics, oscillations, and signal variability are preserved.

The Environmental Overview shows the selected sensor's latest temperature
(°F), relative humidity (%), and measured station pressure (hPa). Sensor
discovery supplies the connectivity status and environmental observation
time. The observation and weather analysis times use local dates, times,
and UTC offsets. Missing readings and timestamps appear as unavailable.

Atmospheric Intelligence displays backend-derived dew point and dew point
spread (°F), vapor pressure deficit (kPa), and actual and saturation vapor
pressure (hPa). It uses the thermodynamics section's analytical status and
source observation time. That time can differ from the latest Environmental
Overview observation when the report is cached. Partial results retain any
valid measurements, and the panel labels stale data and reports retained
after a failed refresh.

Pressure Intelligence displays the calculated sea-level pressure, sensor
elevation, and backend pressure trends for the 1-, 3-, 6-, 12-, and 24-hour
windows. Historical tendencies and rates use measured station pressure.
Each unavailable trend window shows its own status. Rapid changes are
identified by text, arrows, and amber emphasis.

Experimental Weather Forecast displays the backend's Zambretti outlook,
forecast-specific and general pressure tendencies, input pressure and trend
details, and tide compensation state. The forecast shows source observation
and generation times separately. Forecast and general tendencies can differ
because their models use different thresholds. Both panels show their own analysis
status and indicate when results are retained after a failed refresh.

Environmental Risks follows Atmospheric Intelligence. It shows experimental
fog and condensation classifications and the near-saturation alert from the
selected sensor's Weather Intelligence report. The cards show the assessment's
dew point and dew point spreads (°F) and relative humidity (%), alongside the
source observation time and the section's own analytical status. Partial,
stale, and retained assessments are identified separately. Fog potential is
estimated without wind or visibility measurements. Actual surface condensation
also depends on surface temperature, which the sensor does not measure.

Atmospheric Disturbances appears within Environmental Risks. It displays
the experimental classification and disturbance indicators from the selected
sensor's `atmospheric_dynamics` section, with the configured window, sample
count, source observation time, pressure basis, and tide compensation state.
Its short-window backend slopes are shown in hPa/hr, °F/hr, and relative
humidity percentage points/hr. The current engine analyzes station pressure
with tide compensation disabled. Unsuccessful analyses can still report
window and sample metadata. Stale classifications, when supplied, are
identified as past analysis, and a failed refresh labels the retained report.

Simultaneous changes may indicate a local disturbance. Determining its
cause requires additional observations. Possible outflow or frontal passage
is an experimental model classification that requires independent
confirmation. The dashboard does not provide official severe weather warnings.

Saturation Prediction follows Atmospheric Disturbances within Environmental
Risks. It presents the selected sensor's experimental dew point spread trend
and prediction outcome separately. The Weather Intelligence report supplies
the spread (°F), spread rate (°F/hr), analysis window, sample count and minimum,
historical coverage, and source observation timestamp. Historical validity
and the section's analytical status control which results are available.
The six-hour horizon is the engine's model default. The report schema does
not expose a per-analysis prediction horizon.

The API anchors an estimated duration and saturation timestamp to the source
observation. The dashboard displays that timestamp in browser-local time and
keeps the original estimate and observation across cached retrievals and failed
refreshes. An already-saturated result describes the source observation.
The experimental linear projection extrapolates historical dew point spread.
Changes in temperature and humidity can invalidate it. Atmospheric saturation
does not guarantee fog formation.

Advanced Analytics follows Environmental Risks and starts with Atmospheric
Tide Modeling. It uses the selected sensor's `atmospheric_tides.data` from
schema 1.0.0. The `training` fields report sample count, elapsed span between
the first and latest validated observations, configured minimum span (168 hours
by default), remaining span, the backend's span requirement flag, and its
capped 0–100% span accumulation. This snapshot measures elapsed historical
span. Continuous coverage and suitability require separate checks. The engine
currently reports `training_data_validated: false` because it does not perform
training data validation here.

The model availability flag is independent of span accumulation. Model status
is `not_supplied`, `invalid`, or `structurally_valid`. Structural checks
cover required fields, reference and training interval consistency, minimum
duration, and sample count. Scientific accuracy and sensor identity require
independent verification. The report does not expose a fit score or an
independent validation result in this section. Operational API requests do not
supply a fitted model.

For usable results, the dashboard reads `model_characteristics.diurnal` and
`model_characteristics.semidiurnal`. Each supplies `period_hours`,
`amplitude_hpa`, and `phase_degrees` alongside the radian phase and peak and
trough offsets. The backend computes amplitude as the magnitude of the two
harmonic coefficients and phase as the angle of the peak within the cycle
relative to `model_characteristics.reference_timestamp`. The fitter uses
the midpoint of the model training interval as that reference. Zero amplitude
has undefined phase. The peak angle describes the fitted harmonic component
relative to its model reference. It does not give a local peak clock time.
The fitted components characterize periodic pressure variations. Identifying
their physical causes requires independent observations.

`compensation_enabled` describes configuration within the tide analysis.
`compensation_applied` describes diagnostic pressure compensation for the
source observation. `operational_forecast_compensation` is separate and
disabled in the operational configuration. The dashboard displays the tide
analysis timestamp, source observation timestamp, and model phase reference
separately in browser-local time. It retains original timestamps when a report
is cached or retained, and hides harmonic values for stale observations while
labeling the historical support snapshot.

Signal Intelligence follows Atmospheric Tide Modeling in Advanced Analytics.
It presents the experimental `signal_intelligence` section of the selected
sensor's existing Weather Intelligence report. The overview shows the configured
window and reporting interval, the number of validated input observations in
the window, and elapsed historical coverage. Coverage is the observed span
between the first and last selected observations divided by the requested
duration, capped at 100%. A wide span can still include gaps. The reporting
interval is the configured resampling interval.

| Dashboard signal | Backend identifier | Trend | Robust variability |
|---|---|---|---|
| Temperature | `temperature_f` | °F/hr | °F |
| Relative Humidity | `humidity_pct` | percentage points/hr | percentage points |
| Atmospheric Pressure (measured station pressure) | `pressure_hpa` | hPa/hr | hPa |
| Dew Point (derived from temperature and humidity) | `dew_point_f` | °F/hr | °F |

Per-signal coverage is the fraction of populated time bins in the resampled
span. A gap is a run of empty bins. Quality (excellent, good, fair, or poor)
describes analytical suitability and is based on coverage and continuity.
Quality and continuity can be available even when there are too few contiguous
samples for a trend. The backend selects the longest eligible contiguous
segment, breaks ties using the latest end, and caps its length by retaining
the most recent samples in that segment. Analyzed counts and bin-center
timestamps describe that segment, which can precede a gap. The trend is
the least-squares slope per hour; robust variability is 1.4826 times the
median absolute deviation of first differences, divided by the square root
of two. Variability may include both environmental changes and measurement
effects.

Dominant oscillation details use the backend's `period_minutes` and
`frequency_mhz` for a qualifying detection. Detection uses a spectral peak
with autocorrelation corroboration and is limited by the sampling, segment
duration and coverage, and the model's detection criteria. The absence of a
qualifying detection leaves other periodic behavior possible. Identifying
physical causes requires independent investigation.

Environmental Correlation displays the backend's raw Pearson matrix
(`analysis.raw_correlation.matrix`) and paired sample count. The coefficients
use synchronized, contiguous, resampled measurements before detrending.
Constant signals can produce unavailable cells. Blue and amber indicate
negative and positive coefficients, with intensity increasing by magnitude.
Near-zero coefficients use a neutral background, and unavailable cells are
gray. These color bands are presentation choices. Correlation does not
establish causation, and derived dew point is mathematically linked to
temperature and humidity.

Signal Intelligence shows its own availability and preserves valid historical
results when the latest observation is stale. Source observation, analysis,
and per-signal segment times use browser-local time with a UTC offset.
Cached and retained reports keep their original timestamps. The dashboard
supports independent scientific investigation of these experimental results.

System Health and Diagnostics follows Advanced Analytics. Sensor discovery
supplies connectivity and the configured reporting interval independently of
the Weather Intelligence request. The overview shows the overall analysis
status and the backend capability counts. The numerator includes both
`ok` and `partial` results across nine capabilities. Data Quality is an
assessment of the report inputs and capabilities.

Telemetry Freshness and Data Integrity use the report's data quality assessment.
Stale telemetry can remain valid for historical analysis. Observation age
describes the report at analysis time. Input samples are observations submitted
to analysis, and validated samples are those accepted by the engine. Historical
span measures elapsed time in the bounded report input. Sampling continuity
is shown separately in Signal Intelligence. The capability table uses the
data quality status map when a key is present and the corresponding analytical
section status when that key is absent.

Engine Diagnostics counts collection entries. A warning entry contains one
message, and an error entry can contain multiple messages. The backend includes
invalid-data assessments and analytical errors in the error collection.
Incomplete collections show an unavailable count and retain readable entries.
Warnings can describe scientific limitations and insufficient history. The warning
disclosure stays open during same-sensor refreshes and closes on sensor change.

Software Information uses the dashboard release label and report engine and
schema versions. Source observation, analysis, and successful retrieval times
appear separately in browser-local time with UTC offsets. Cached retrievals
keep the original observation and analysis times. Failed refreshes label the
retained snapshot and preserve its previous successful retrieval time. Tide
compensation configuration, diagnostic application, and operational forecast
application are shown independently.

Historical temperature, humidity, and station pressure charts follow
System Health and Diagnostics, with a selectable history range for the
active sensor.
Telemetry refreshes every 30 seconds. The selected sensor's Weather
Intelligence report refreshes independently every 60 seconds and on
selection. The indicator reflects the report's analytical availability,
including partial and stale results. If refresh fails, a previously
retrieved report for the current selection is marked as retained, and
its analysis time continues to identify the original analysis. A cached
report keeps its original analysis time across successful retrievals.

## Hardware

### Current Sensor Platform

| Component | Description |
|---|---|
| Microcontroller | ESP32 |
| Environmental sensor | BME280 |
| Communication | Wi-Fi / HTTP |
| Power management | ESP32 deep sleep |
| Reporting interval | Approximately 300 seconds |
| Current power source | USB wall power |
| Server | VaporCore virtual machine |

### Outdoor Sensor Development

Outdoor sensor deployment will proceed through incremental
hardware development stages.

#### Stage 1 - Sheltered Outdoor Prototype

- Sheltered, shaded outdoor installation
- USB wall power
- Outdoor-rated power arrangements
- White PLA prototype electronics enclosure
- La Crosse environmental radiation shield
- BME280 thermal separation from the ESP32
- Outdoor temperature and humidity evaluation
- Wireless communication verification

#### Stage 2 - Solar and Battery Integration

- Solar charging system
- Rechargeable lithium battery
- Battery protection and charging circuitry
- Power consumption characterization
- Deep-sleep optimization
- Battery endurance evaluation
- Battery and power monitoring

#### Stage 3 - Permanent Outdoor Sensor Node

- Weather-resistant electronics enclosure
- UV-resistant enclosure materials
- Environmental protection
- Permanent mounting provisions
- Long-term outdoor telemetry collection
- Operational reliability assessment

### Garden camera

[Solar Intelligence](docs/SOLAR.md) estimates daylight and solar elevation locally for the garden.

VaporGrow displays the latest authenticated frame and can archive physical camera JPEGs on a dedicated Linux filesystem. See [camera setup and archive checks](docs/CAMERAS.md). See [hourly and daily time-lapses](docs/TIMELAPSE.md).

### Planned Hardware Extensions

- Soil moisture sensors
- Rainfall measurement
- Irrigation control valves
- Liquid fertilizer dispensing
- Additional distributed sensor nodes

## Software Technology

| Technology | Application |
|---|---|
| Python | Server application and analytical models |
| FastAPI | REST API |
| Uvicorn | ASGI application server |
| SQLite | Environmental telemetry storage |
| JavaScript | Dashboard functionality |
| Chart.js | Historical data visualization |
| HTML/CSS | Web interface |
| ESP32 / Arduino | Embedded sensor firmware |
| unittest | Automated software verification |
| Git | Software configuration management |
| GitHub | Centralized source control |
| Linux | Server operating environment |
| systemd | Application service management |
| Proxmox VE | Virtualized infrastructure |

## Repository Structure

```text
vaporGrow/
├── main.py
├── weather_intelligence.py
├── signal_processing.py
├── weather_engine.py
├── weather_service.py
├── requirements.txt
├── static/
│   ├── index.html
│   ├── dashboard.js
│   └── style.css
├── tests/
├── .gitignore
├── AGENTS.md
├── LICENSE
└── README.md
```

### Module Responsibilities

| Module | Responsibility |
|---|---|
| main.py | Server application, telemetry ingestion, and API endpoints |
| weather_intelligence.py | Atmospheric mathematics and weather models |
| signal_processing.py | Environmental signal processing and quality assessment |
| weather_engine.py | Unified analytical orchestration and report generation |
| weather_service.py | Database integration, sensor configuration, and caching |
| static/ | Web dashboard and visualization |
| tests/ | Automated software verification |
| AGENTS.md | Engineering instructions for AI-assisted development |
| README.md | Project documentation |

Operational databases, virtual environments, credentials,
and generated Python files must remain outside source control.

## Development Environment

### Clone the Repository

```bash
git clone git@github.com:register76/vaporGrow.git
cd vaporGrow
```

### Create a Python Virtual Environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Start the Development Server

```bash
uvicorn main:app --host 127.0.0.1 --port 8000
```

Dashboard:

```text
http://localhost:8000/dashboard
```

Interactive API documentation:

```text
http://localhost:8000/docs
```

### Execute Automated Tests

```bash
python3 -m unittest discover -s tests -q
```

Run the dashboard integration tests with Node.js 18 or later:

```bash
node --test tests/*.test.cjs
```

### Dashboard polling and historical retrieval

The dashboard runs one telemetry timer every 30 seconds and one Weather
Intelligence timer every 60 seconds. A successful telemetry cycle discovers
sensors and refreshes history for the current selection. If discovery fails,
the last known selection and its telemetry remain visible with a discovery
warning. Weather polling continues for that sensor, and scheduled history
refresh resumes after discovery succeeds. Before discovery establishes a
sensor, the dashboard makes no sensor-specific requests.

Discovery, history, and weather requests have deadlines of 10, 15, and
20 seconds respectively, including response-body retrieval and asynchronous
JSON decoding. Each request has its own abort signal. A request already
active for the current context coalesces overlapping refreshes. After a
failure or timeout, the next scheduled cycle can make a fresh request.

A sensor change starts fresh history and weather retrieval. A range change
starts history only. Each history selection has its own context, even when
returning to an earlier sensor or range. Superseded requests are canceled,
and only the active owner can update the current status or data.

Historical Telemetry reports loading, refreshing, successful retrieval,
empty results, timeout, and retrieval failure. A failed refresh keeps
matching nonempty data and its last successful retrieval time. A new
selection clears the previous series, and a successful empty result clears
the series and records the new retrieval time. The timestamp is the
dashboard's local time when it accepted history and is separate from
observation and weather analysis times. Chart availability is shown
independently. If Chart.js loads late, it renders the current history
selection without sending more API requests.

## Software Verification

VaporGrow maintains an automated regression test suite
covering mathematical correctness, analytical behavior,
data validation, service integration, and API functionality.

### Verified Software Baseline

| Metric | Result |
|---|---|
| Automated tests | 335 |
| Passing tests | 335 |
| Failing tests | 0 |
| Regression status | PASS |
| Weather backend integration | Complete |
| Production API deployment | Complete |
| Production telemetry continuity | Verified |
| Main branch integration | Complete |

Baseline merge commit: `058ce9d`

Verification date: November 27, 2026

### Verification Coverage

- Atmospheric thermodynamics
- Pressure trend estimation
- Pressure tendency classification
- Weather forecasting
- Condensation risk
- Fog potential
- Atmospheric disturbance detection
- Historical saturation prediction
- Atmospheric tide modeling
- Harmonic pressure compensation
- Statistical regression assessment
- Environmental signal processing
- Unified weather report generation
- Telemetry database integration
- Report caching
- Concurrent cache access
- HTTP API integration
- Sensor isolation
- Fault-tolerant sensor discovery
- Legacy API compatibility

### Production Performance

Initial production acceptance testing demonstrated:

| Metric | Observed Result |
|---|---|
| Uncached weather API response | 180.24 ms |
| Mean cached API response | 5.60 ms |
| Observed cache speedup | 32.2x |
| Observed response time reduction | 96.9% |

These measurements represent an initial production acceptance
test and are not a comprehensive performance benchmark.

### Scientific Validation

Automated software verification establishes implementation
behavior against defined requirements and test cases.

It does not establish the scientific accuracy of experimental
weather predictions under all environmental conditions.

Further validation will include:

- Outdoor sensor characterization
- Long-duration environmental telemetry collection
- Atmospheric tide coefficient stability assessment
- Independent model validation datasets
- Forecast performance assessment
- Environmental oscillation characterization
- Comparison against external weather observations

Experimental weather intelligence must not be used as the
sole basis for safety-critical decisions.

## Development Philosophy

VaporGrow follows an incremental engineering development approach:

1. Establish functional requirements.
2. Develop modular implementations.
3. Implement automated verification.
4. Validate functionality.
5. Integrate capabilities.
6. Establish stable software baselines.
7. Deploy and evaluate operational performance.
8. Document results and limitations.

The project emphasizes:

- Modular architecture
- Mathematical correctness
- Numerical stability
- Traceable software changes
- Automated regression testing
- Operational reliability
- Scientific transparency
- Separation of application code and operational data
- Incremental capability development

## Source Control Strategy

The main branch represents the verified software integration baseline.

Development follows a feature branch workflow:

1. Create a feature branch from main.
2. Implement incremental capabilities.
3. Add automated verification.
4. Execute the complete regression suite.
5. Perform integration and operational verification.
6. Merge verified changes into main.
7. Retire obsolete feature branches.
8. Establish release tags at appropriate milestones.

Existing release tags:

- v0.3
- v0.4
- v0.5

The current development baseline is v0.6-dev.

## Development Roadmap

**[Add, change or remove a journal user](docs/GARDEN_USERS.md)** covers dashboard access, local roles and verification.

[Garden Journal API](docs/GJ-003B.md) supports authenticated history and manual entry for a configured bed. Access is disabled until configured. See the [storage contract](docs/GJ-003A.md) for the activity fields.

[Home Garden setup and plant registration](docs/GJ-002.md) adds a read-only dashboard selector after explicit local setup. The [GJ-001 schema](docs/GJ-001.md) is required.

[Garden Journal and dashboard design](docs/GARDEN_JOURNAL.md) covers mobile entry, soil preparation, task history and the GJ-001 through GJ-010 roadmap. The first field trial can proceed while the sensor PCB is in transit.

Use the [Spring 2027 mission](#spring-2027-mission) to prioritize work across releases.

| Version | Capability | Status |
|---|---|---|
| v0.3 | Stable sensor integration | Complete |
| v0.4 | Environmental monitoring dashboard | Complete |
| v0.5 | Multiple sensor support | Complete |
| v0.6 | Outdoor enclosure and solar power | In development |
| v0.7 | Soil moisture and rainfall monitoring | Planned |
| v0.8 | Advanced garden analytics | Planned |
| v0.9 | Secure remote access | Planned |
| v1.0 | Operational garden monitoring platform | Planned |
| v1.1 | Manual irrigation valve control | Planned |
| v1.2 | Scheduled irrigation | Planned |
| v1.3 | Closed-loop intelligent irrigation | Planned |

### Garden dashboard priorities

Lead the overview with **What needs doing in the garden today?** Prioritize garden tasks over new weather features. Keep all existing weather readings, history, forecasts and alerts available. Review their usefulness after field experience before considering any removal.

1. **Prepare the bed.** Show the next task and the last completed action for the 4 × 8 ft bed. Start with grass regrowth, soil sampling, pending results and bed preparation.
2. **Track fertilizer and amendments.** Show lab recommendations alongside a dated log of what was actually applied, including product, amount, units and bed area treated. Keep planned and completed work distinct.
3. **Follow the crops.** Track sowing, transplanting, watering, observations and harvest for the three tomatoes and Genovese basil. Surface relevant weather and photos alongside those tasks.

### v0.6 environmental station

Continue hardware work alongside dashboard development. Track manual garden tasks even before the permanent station is ready.

- [ ] Integrate the VG-CTRL-001 Rev A PCB and confirm sensor readings and telemetry delivery.
- [ ] Verify solar panel charging in daylight and battery operation overnight with the assembled node.
- [ ] Install the shielded station beside the garden bed and confirm five-minute reporting across a day and night at the final location.

### Soil Chemistry — planned

Establish a baseline for the 4 × 8 ft raised bed before adding compost,
lime or fertilizer. Submit a composite soil sample to UF/IFAS for the
[standard vegetable garden fertility test](https://ask.ifas.ufl.edu/publication/SS187).
Record the sampling date, bed and sample IDs, and recent grass cutback.

The planned **Soil Chemistry** dashboard section will support:

- Manual entry of laboratory results, including pH, phosphorus, potassium,
  calcium, magnesium, sulfur and reported micronutrients. Preserve the lab,
  test method and units. Leave unreported measurements blank.
- Separate records for lab recommendations and actual amendments, including
  application dates and amounts.
- Season-to-season comparisons against the baseline for the same bed and
  compatible test methods, alongside soil moisture and temperature history.

Keep periodic lab results distinct from live sensor readings.

### Weather Intelligence Development

Weather intelligence is being developed as a supporting
capability within the VaporGrow platform.

| Capability | Status |
|---|---|
| Atmospheric mathematics | Complete |
| Pressure trend intelligence | Complete |
| Experimental weather forecasting | Implemented |
| Condensation risk assessment | Implemented |
| Fog potential assessment | Implemented |
| Atmospheric disturbance detection | Implemented |
| Historical saturation prediction | Implemented |
| Atmospheric tide modeling | Implemented |
| Environmental signal processing | Complete |
| Unified weather intelligence engine | Complete |
| Live telemetry integration | Complete |
| Production weather API | Complete |
| Report caching | Complete |
| Backend integration into main | Complete |
| Advanced weather dashboard | Next milestone |
| Outdoor scientific validation | Planned |
| Operational tide compensation | Deferred pending validation |

### Next Software Milestone

**Phase 13 - Weather Intelligence Dashboard**

Proposed dashboard architecture:

- Environmental overview
- Atmospheric intelligence
- Environmental risks
- Advanced analytics
- System health and diagnostics

Development will begin with dashboard architecture and
visual design before frontend implementation.

### Future Research and Development

- Weather-aware irrigation
- Automated liquid fertilizer dispensing
- Garden video streaming
- Scheduled image capture
- Seasonal time-lapse photography
- Environmental and image data correlation
- Plant health analysis
- Computer vision
- Predictive garden management
- Long-duration atmospheric modeling
- Environmental sensor characterization

## Infrastructure

VaporGrow is part of the VaporWare Labs technology ecosystem.

The application is designed to operate on VaporCore infrastructure
while maintaining independence from proprietary cloud-based
environmental monitoring services.

The production application operates as a managed Linux
systemd service using Uvicorn.

Operational data is maintained independently of Git source control.

## License

VaporGrow is distributed under the terms defined in the LICENSE file.

## About VaporWare Labs

VaporWare Labs is an independent engineering and technology
development initiative exploring embedded systems, automation,
software engineering, intelligent systems, and self-hosted
computing infrastructure.

Website: https://vaporwarelabs.org

---

**VaporGrow — Observe. Understand. Automate.**

**VaporWare Labs | VW4E**

### Battery power dashboard

Open Power on the dashboard to compare Wi-Fi connected and sleep-entry
snapshots for the selected sensor. The independent range selector uses 1, 6,
24 (default), or 168 hours of VM receipt history. Each successful sensor
discovery refreshes power data through the existing GET /api/power endpoint.
For remote access the authenticated proxy must allow this GET path and
/static/power.js. Verify LAN access separately before changing proxy rules.

Approximate sample time is received_at minus age_ms, including a small
transport delay. Sleep entry often arrives with the next report. Each phase
shows sample extrema and arithmetic means. Positive current indicates
discharge and negative current indicates charging, with the API classifying
±2.5 mA as near zero. Snapshot means cannot measure energy or battery life.

A gap is a separation above 1.5 reporting intervals within a phase.
Stale means older than two intervals by browser time. The fallback interval
is 300 seconds. Single-phase counts cover only reports with power data.
Reports with no power samples and gaps beyond the first or last sample
cannot be counted from this endpoint alone.
