# Weather and telemetry reference

[Back to VaporGrow](../README.md) · [Solar estimates](SOLAR.md)

Use this guide to interpret the environmental panels, especially when a report is partial, cached or stale. The weather engine supports garden observations. Forecasts and risk estimates are experimental. Operational tide compensation remains disabled.

## Weather calculations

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

These analyses cover temperature, relative humidity, atmospheric pressure and dew point.

Signal processing and atmospheric mathematics are implemented
using the Python standard library without requiring NumPy or SciPy.

### Unified Weather Intelligence Engine

The unified weather engine integrates the analytical subsystems
into a structured, versioned weather report.

The report contains ten analytical sections.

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

Engine **0.1.0** produces weather report schema **1.0.0**.

### Weather Service

The weather service integrates the analytical engine with
the operational telemetry database.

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

The service uses the following defaults.

| Parameter | Value |
|---|---|
| Cache lifetime | 60 seconds |
| Maximum cached reports | 32 |
| Historical retrieval window | 30 days |

Reports containing analytical errors are not admitted to the cache.

## Web dashboard

The sticky navigation links to Overview, History, Camera (when available), Power, Atmosphere, Risks, Analytics and Health. Jumping to a section preserves the
selected sensor, history range, open diagnostic warnings, and current weather
report. At narrow widths, the navigation, correlation matrix, and pressure
trend table can scroll horizontally within their own regions. Use Tab to reach
these regions, Enter to follow section links, and the arrow keys to scroll a
focused table when it overflows. Long selected sensor IDs also appear in full
below the header controls.

Historical charts use [locally hosted Chart.js 4.4.9](../static/vendor/chartjs/README.md).
The dashboard starts sensor discovery and schedules its 30-second telemetry and
60-second weather refreshes before requesting the chart script asynchronously.
While the script loads, the dashboard retains the latest historical result so
the charts can render it as soon as they initialize. Charts use local assets. Remote access and Cloudflare signing-key refresh require connectivity.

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

### Overview and history

The Environmental Overview shows the selected sensor's latest temperature
(°F), relative humidity (%), and measured station pressure (hPa). Sensor
discovery supplies the connectivity status and environmental observation
time. The observation and weather analysis times use local dates, times,
and UTC offsets. Missing readings and timestamps appear as unavailable.

Historical Telemetry plots temperature, humidity and station pressure for the selected sensor and time range.

### Atmospheric Intelligence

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

### Environmental Risks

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

### Advanced Analytics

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

### Signal Intelligence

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
the least-squares slope per hour. Robust variability is 1.4826 times the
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

### System Health and Diagnostics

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

### Battery power

Open Power on the dashboard to compare Wi-Fi connected and sleep-entry
snapshots for the selected sensor. The independent range selector uses 1, 6,
24 (default), or 168 hours of VM receipt history. Each successful sensor
discovery refreshes power data through the existing `GET /api/power` endpoint.
For remote access the authenticated proxy must allow this GET path and
`/static/power.js`. Verify LAN access separately before changing proxy rules.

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

## Historical performance measurements

| Metric | Observed Result |
|---|---|
| Uncached weather API response | 180.24 ms |
| Mean cached API response | 5.60 ms |
| Observed cache speedup | 32.2x |
| Observed response time reduction | 96.9% |

These measurements represent an initial production acceptance
test and are not a comprehensive performance benchmark.

## Scientific validation

Automated software verification establishes implementation
behavior against defined requirements and test cases.

It does not establish the scientific accuracy of experimental
weather predictions under all environmental conditions.

Field validation is planned in the following areas.

- Outdoor sensor characterization
- Long-duration environmental telemetry collection
- Atmospheric tide coefficient stability assessment
- Independent model validation datasets
- Forecast performance assessment
- Environmental oscillation characterization
- Comparison against external weather observations

Experimental weather intelligence must not be used as the
sole basis for safety-critical decisions.
