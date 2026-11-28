cd ~/vaporgrow

cat > AGENTS.md <<'EOF'
# VaporGrow — Engineering Agent Instructions

## 1. Project Identity

- **Project:** VaporGrow
- **Organization:** VaporWare Labs
- **Mission:** Environmental monitoring, weather intelligence, and intelligent garden automation.
- **Tagline:** Observe. Understand. Automate.
- **Repository:** register76/vaporGrow
- **Development philosophy:** Incremental, disciplined engineering.

VaporGrow is a self-hosted engineering platform that combines embedded
environmental sensors, atmospheric modeling, environmental signal
processing, historical telemetry analysis, and garden automation.

Treat VaporGrow as a long-term engineering project rather than a
disposable prototype.

## 2. General Engineering Principles

All development activities shall emphasize:

- Correctness over implementation speed.
- Simplicity over unnecessary complexity.
- Modular software architecture.
- Scientific and mathematical integrity.
- Maintainability and readability.
- Automated software verification.
- Backward compatibility where practical.
- Operational reliability.
- Traceability of engineering decisions.
- Incremental capability development.

Avoid unnecessary dependencies, architectural changes, and
speculative functionality.

Do not implement capabilities outside the requested scope without
explicit authorization.

## 3. Development Workflow

Before modifying software:

1. Review the repository structure.
2. Review README.md and AGENTS.md.
3. Identify the current development branch.
4. Understand the existing implementation.
5. Review relevant automated tests.
6. Establish the scope of the requested change.
7. Identify potential regression risks.
8. Confirm the intended integration baseline.
9. Establish existing test results when practical.

During implementation:

1. Make focused, incremental changes.
2. Follow established coding conventions.
3. Maintain separation of module responsibilities.
4. Add or update automated tests.
5. Document significant engineering assumptions.
6. Avoid unrelated refactoring.

Before declaring work complete:

1. Execute applicable automated tests.
2. Execute the full regression suite when practical.
3. Review the resulting source code changes.
4. Identify unresolved issues and limitations.
5. Summarize the implementation and verification results.

Do not claim successful verification unless the applicable tests
were actually executed and passed.

The main branch represents the verified software integration baseline.

New software development should occur on an explicitly authorized
feature branch created from main.

Do not overwrite uncommitted work or modify unrelated files.

## 4. Software Architecture

Maintain clear separation between the following software components.

### main.py

Responsible for:

- Server application functionality.
- Telemetry ingestion.
- FastAPI endpoints.
- Application orchestration.
- Legacy telemetry database interaction.
- Sensor discovery and health reporting.
- HTTP request validation and error handling.

Avoid embedding complex atmospheric or signal processing algorithms
directly in this module.

Delegate weather report generation, analytical configuration,
and historical weather telemetry retrieval to weather_service.py.

### weather_intelligence.py

Responsible for:

- Atmospheric thermodynamics.
- Dew point and vapor pressure calculations.
- Weather forecasting algorithms.
- Environmental risk assessment.
- Atmospheric pressure analysis.
- Pressure tendency classification.
- Atmospheric disturbance detection.
- Historical saturation prediction.
- Atmospheric tide modeling.
- Harmonic pressure compensation.
- Statistical model fit assessment.

Maintain independently testable calculation functions wherever
practical.

Keep atmospheric mathematics independent of database access,
HTTP services, and presentation-layer functionality.

### signal_processing.py

Responsible for:

- Environmental signal processing.
- Sampling interval characterization.
- Time-series resampling.
- Data continuity assessment.
- Measurement variability estimation.
- Signal filtering and detrending.
- Autocorrelation analysis.
- Spectral analysis.
- Dominant oscillation detection.
- Correlation and cross-correlation analysis.
- Telemetry quality assessment.
- Signal validation and characterization.

Keep signal processing algorithms independent of database access,
HTTP services, and presentation-layer functionality.

### weather_engine.py

Responsible for:

- Unified weather intelligence orchestration.
- Centralized analytical telemetry validation.
- Historical analysis window selection.
- Observation freshness assessment.
- Analytical capability status reporting.
- Weather report schema management.
- Analytical warnings and diagnostics.
- Integration of atmospheric and signal processing models.

The weather engine shall remain independent of HTTP request handling,
database access, caching, and dashboard presentation.

Preserve deterministic analysis through explicit time inputs.

Do not duplicate mathematical implementations already provided by
weather_intelligence.py or signal_processing.py.

### weather_service.py

Responsible for:

- Read-only historical weather telemetry retrieval.
- Sensor-specific analytical configuration.
- Weather report generation.
- Weather report caching.
- Cache expiration and eviction.
- Cache concurrency management.
- Strict JSON serialization validation.
- Database and telemetry decoding error handling.

Preserve sensor isolation and configuration-specific cache isolation.

Do not introduce atmospheric mathematics into the service layer.

Do not modify operational telemetry during weather report generation.

### static/

Responsible for:

- Dashboard presentation.
- User interaction.
- Environmental data visualization.
- Weather intelligence visualization.
- Responsive presentation.

Avoid duplicating authoritative scientific calculations in the browser.

Use the unified weather API as the authoritative source of weather
intelligence results.

Dashboard implementations shall:

- Preserve the established VaporGrow visual identity.
- Preserve existing environmental monitoring functionality.
- Distinguish measured, calculated, estimated, and predicted quantities.
- Display appropriate units.
- Handle unavailable and insufficient-data results.
- Distinguish stale observations from current observations.
- Distinguish report generation time from observation time.
- Clearly identify experimental analytical results.
- Handle partial weather reports without discarding valid sections.
- Preserve sensor selection and sensor isolation.
- Prevent outdated asynchronous responses from replacing newer data.
- Safely render externally supplied values.
- Remain usable on desktop and mobile displays.

Do not interpret an HTTP 200 response as evidence that every
analytical capability produced a valid result.

Do not substitute zero for unavailable analytical values.

Do not change the weather report schema merely to simplify dashboard
implementation without architectural review.

### tests/

Responsible for automated software verification.

Maintain tests alongside the capabilities they verify.

Preserve existing regression coverage.

### README.md

Responsible for project-level documentation, including:

- Project identity.
- System architecture.
- Implemented capabilities.
- Development environment.
- API documentation.
- Verification baselines.
- Development roadmap.
- Known limitations.

### AGENTS.md

Responsible for engineering instructions, development standards,
architectural boundaries, and agent authorization requirements.

Do not independently weaken or remove engineering restrictions
defined in this document.

## 5. Scientific and Mathematical Integrity

Weather intelligence and signal processing algorithms shall be
treated as engineering models.

When implementing or modifying an algorithm:

- Identify the mathematical basis.
- Document equations and assumptions.
- Explicitly identify input and output units.
- Define valid operating ranges.
- Identify boundary conditions.
- Consider numerical stability.
- Consider measurement uncertainty.
- Handle invalid or insufficient input data.
- Identify limitations of the model.
- Provide appropriate automated verification.

Where practical, reference established scientific literature or
authoritative technical documentation.

Do not invent scientific constants, equations, references, or
empirical relationships.

Distinguish measured quantities from calculated quantities,
estimated quantities, and predicted quantities.

Do not represent an experimental forecasting model as a validated
operational forecasting capability without supporting evidence.

Automated software verification and scientific model validation
are separate engineering activities.

Passing automated tests does not establish the predictive accuracy
of an atmospheric model under real environmental conditions.

### Atmospheric Tide Modeling

Atmospheric tide modeling and harmonic pressure compensation
remain experimental.

Operational atmospheric tide compensation shall remain disabled
until explicitly approved following scientific validation.

Do not:

- Automatically enable atmospheric tide compensation.
- Apply compensated pressure to operational weather forecasts.
- Apply compensated pressure to atmospheric disturbance detection.
- Reduce minimum training requirements merely to obtain a model.
- Treat historical data duration alone as evidence of training quality.
- Treat improved in-sample regression fit as independent validation.
- Represent indoor measurements as validated outdoor weather observations.

Preserve the original station pressure measurements.

The current minimum atmospheric tide model training duration
is seven days.

Longer, consistent outdoor telemetry records are preferred
for scientific evaluation.

Experimental weather intelligence shall not be presented as a
safety-critical weather warning system.

## 6. Environmental Telemetry

Preserve the integrity of original environmental measurements.

- Do not silently overwrite raw sensor measurements.
- Distinguish raw, validated, filtered, compensated, and derived data.
- Preserve sensor identity.
- Preserve measurement timestamps.
- Support sensor-specific reporting intervals.
- Account for missing, delayed, duplicate, and irregularly spaced samples.
- Account for sensor measurement limitations.
- Avoid assuming uniform sampling intervals unless explicitly established.

Signal processing shall not conceal meaningful environmental events.

Data quality assessments should communicate uncertainty rather than
imply unsupported measurement accuracy.

Do not silently interpolate missing telemetry or conceal significant
data gaps.

Preserve the distinction between:

- Observation time.
- Telemetry ingestion time.
- Analytical report generation time.
- Cached report retrieval time.

## 7. Units and Numerical Conventions

Use consistent, explicitly documented engineering units.

Preferred internal conventions:

| Quantity | Preferred unit |
|---|---|
| Temperature | Degrees Celsius |
| Atmospheric pressure | hPa |
| Relative humidity | Percent |
| Time intervals | Seconds |
| Elevation | Meters |
| Vapor pressure deficit | kPa |
| Timestamps | UTC |

Convert to user-preferred display units at the presentation boundary
where practical.

Existing interface contracts take precedence over preferred
internal conventions.

The current telemetry ingestion interface uses:

- Temperature in degrees Fahrenheit.
- Relative humidity in percent.
- Atmospheric pressure in hPa.

Analytical functions may use Celsius internally where required by
their mathematical definitions.

Explicitly identify pressure trend units as hPa per hour and
humidity trend units as percentage points per hour where applicable.

Do not confuse relative percentage change with percentage-point change.

Do not change existing unit conventions or API contracts without
evaluating compatibility and obtaining approval when necessary.

Avoid premature rounding of intermediate calculations.

Use appropriate floating-point tolerances in numerical tests.

## 8. Automated Software Verification

Automated testing is a core engineering requirement.

New analytical capabilities should include tests covering:

- Nominal operating conditions.
- Boundary conditions.
- Invalid inputs.
- Missing data.
- Insufficient historical data.
- Numerical precision.
- Extreme but physically plausible conditions.
- Irregular sampling intervals, where applicable.
- Regression against previously established behavior.

Where possible, verify analytical results against independently
calculated reference values.

Tests shall be deterministic and shall not depend on live sensors,
production databases, external network services, or the current
system time unless explicitly designed as integration tests.

Do not weaken, remove, or bypass existing tests merely to obtain
a passing result.

Report existing test failures separately from failures introduced
by the current change.

### Regression Test Command

The standard full regression command is:

```bash
python3 -m unittest discover -s tests -q
```

Install the documented project dependencies in the local
development virtual environment before running integration tests.

The HTTP integration tests use isolated application processes
and temporary SQLite databases.

Do not replace isolated integration testing with requests that
modify the operational application.

### Weather Service and API Verification

Weather service and API changes should consider verification of:

- Sensor isolation.
- Historical telemetry retrieval.
- Invalid and malformed telemetry.
- Stale observations.
- Insufficient historical data.
- Cache expiration.
- Cache eviction.
- Concurrent cache access.
- Cache configuration isolation.
- Strict JSON serialization.
- HTTP error handling.
- Existing API compatibility.

### Dashboard Verification

Dashboard changes should consider verification of:

- Successful weather report rendering.
- Partial weather reports.
- Missing analytical values.
- Stale observations.
- Failed API requests.
- Sensor switching.
- Asynchronous request ordering.
- Existing historical chart functionality.
- Responsive presentation.
- Experimental model identification.
- Analytical warnings and diagnostics.

Execute the full regression suite before integration into main.

If the environment prevents complete verification, report the
limitation rather than claiming successful verification.

## 9. Database and Operational Data Protection

VaporGrow uses SQLite for environmental telemetry storage.

The operational database is not a development artifact.

Agents shall not:

- Commit operational databases to source control.
- Delete operational telemetry.
- Modify production database contents.
- Reset the operational database.
- Execute destructive database migrations.
- Use production data for automated testing without authorization.

Database schema changes require consideration of backward
compatibility, migration procedures, backup requirements,
and recovery procedures.

Use isolated or temporary databases for automated testing.

The application supports the VAPORGROW_DB_PATH environment
variable for selecting an isolated telemetry database.

Configure database isolation before importing or starting the
application during development and testing.

The application initializes its configured database during startup.

Do not assume that importing the application or starting a
development server is a read-only operation.

Use read-only SQLite connections for authorized inspection
of operational telemetry.

Preserve existing telemetry ingestion compatibility.

Do not change database schemas without explicit authorization
and an approved migration and recovery approach.

## 10. Embedded Systems and Hardware

VaporGrow supports ESP32-based environmental sensor nodes.

Hardware-related development shall consider:

- Power consumption.
- Deep-sleep operation.
- Battery capacity.
- Solar charging limitations.
- Wireless communication reliability.
- Sensor measurement accuracy.
- Environmental exposure.
- Recovery following power interruptions.
- Long-term unattended operation.

Do not assume proposed hardware has been purchased, installed,
or validated.

Document electrical assumptions, voltage requirements,
and interface requirements.

Changes affecting sensor firmware or communication protocols
shall consider compatibility with existing deployed sensor nodes.

### Outdoor Sensor Development

Outdoor sensor development shall proceed incrementally.

#### Stage 1 - Sheltered Outdoor Prototype

- Sheltered and shaded outdoor installation.
- USB wall power.
- Appropriate outdoor-rated power arrangements.
- Prototype white PLA electronics enclosure.
- La Crosse environmental radiation shield.
- Thermal separation between the ESP32 and BME280.
- Preservation of sensor airflow.
- Outdoor environmental measurement evaluation.
- Wireless communication verification.

#### Stage 2 - Solar and Battery Integration

- Solar charging system.
- Rechargeable battery integration.
- Battery protection.
- Power consumption characterization.
- Deep-sleep optimization.
- Battery endurance evaluation.
- Battery and power monitoring.

#### Stage 3 - Permanent Outdoor Sensor Node

- Weather-resistant electronics enclosure.
- UV-resistant enclosure materials.
- Environmental protection.
- Permanent mounting provisions.
- Long-term outdoor telemetry collection.
- Operational reliability assessment.

Do not represent prototype materials or power arrangements
as validated permanent outdoor solutions.

Do not claim battery endurance or solar charging performance
without appropriate measurements or clearly identified estimates.

## 11. Automation and Safety

Future VaporGrow capabilities may include irrigation control,
fertilizer dispensing, and other physical automation.

Physical control systems shall prioritize safe failure behavior.

Design objectives include:

- Fail-closed irrigation valves.
- Maximum watering duration limits.
- Local safety enforcement.
- Protection against communication loss.
- Protection against repeated or unintended commands.
- Manual override capabilities.
- Explicit actuator state reporting.
- Recovery following power interruptions.

Do not implement autonomous physical control without explicit
authorization and appropriate verification.

Do not assume network connectivity is sufficient to guarantee
safe actuator operation.

## 12. Security

Never commit:

- Passwords.
- API keys.
- Authentication tokens.
- Private SSH keys.
- Wi-Fi credentials.
- Operational databases.
- Private infrastructure configuration.

Respect repository exclusion rules.

Do not introduce unnecessary network exposure.

Do not disable authentication, certificate validation, or
security controls merely to simplify implementation.

Treat externally supplied telemetry and user inputs as
potentially invalid or untrusted.

Identify security implications associated with new dependencies,
interfaces, and remote access capabilities.

Use safe rendering practices when displaying externally
supplied values in the browser.

Do not expose sensitive operational details through API
error responses.

## 13. Git and Configuration Management

Preserve existing Git history and release tags.

The main branch is the verified software integration baseline.

Feature branches should be created from the current main branch
following project owner authorization.

Agents shall:

- Work on an explicitly authorized development branch.
- Use descriptive commit messages.
- Keep commits focused on related engineering changes.
- Preserve existing release baselines.
- Review changes before committing.
- Identify any unintended modifications.

Before integration:

- Review the complete change set.
- Execute the full regression suite.
- Identify unresolved verification limitations.
- Confirm compatibility with existing interfaces.
- Obtain the required integration approval.

Agents shall not, without explicit authorization:

- Push directly to main.
- Force-push branches.
- Rewrite published Git history.
- Delete branches.
- Delete or modify release tags.
- Create new release tags.
- Merge pull requests.
- Merge changes into main.
- Create new software releases.
- Change repository visibility or permissions.

Retire feature branches only after confirming their commits
are incorporated into the intended integration baseline
and receiving explicit authorization.

Use pull requests for review and integration when requested.

Do not treat successful automated testing as authorization
to merge, push, release, or deploy software.

## 14. Operational Environment

VaporGrow operates on VaporCore, the VaporWare Labs virtualized
computing infrastructure.

Development and operational environments shall be treated as
separate logical environments, even when hosted on the same
virtual machine.

The operational application uses:

- Linux.
- FastAPI.
- Uvicorn.
- SQLite.
- systemd.
- VaporCore virtualized infrastructure.

Agents shall not, without explicit authorization:

- Deploy software to VaporCore.
- Restart operational services.
- Modify systemd configuration.
- Modify firewall or network configuration.
- Modify production environment variables.
- Install system-wide dependencies.
- Access operational credentials.
- Interrupt sensor data collection.

Successful software development does not constitute
authorization to deploy.

Production deployment planning should consider:

- Existing application availability.
- Operational database integrity.
- Backup and recovery requirements.
- Compatibility with deployed sensor nodes.
- Service restart requirements.
- Post-deployment acceptance testing.
- Telemetry continuity.

Avoid unnecessary production service restarts.

## 15. Development Roadmap

Respect the established VaporGrow roadmap.

| Version | Primary capability |
|---|---|
| v0.3 | Stable sensor integration |
| v0.4 | Environmental monitoring dashboard |
| v0.5 | Multiple sensor support |
| v0.6 | Outdoor enclosure and solar power |
| v0.7 | Soil moisture and rainfall monitoring |
| v0.8 | Advanced garden analytics |
| v0.9 | Secure remote access |
| v1.0 | Operational garden monitoring |
| v1.1 | Manual irrigation valve control |
| v1.2 | Scheduled irrigation |
| v1.3 | Closed-loop intelligent irrigation |

The current development version remains v0.6-dev.

Do not independently change version assignments or release criteria.

### Weather Intelligence Development

Weather intelligence and environmental signal processing
are supporting capabilities within the VaporGrow platform.

Weather Intelligence backend development through Phase 12
has been completed, verified, deployed, and integrated into main.

Implemented capabilities include:

- Atmospheric thermodynamics.
- Pressure trend intelligence.
- Experimental weather forecasting.
- Condensation risk assessment.
- Fog potential assessment.
- Atmospheric disturbance detection.
- Historical saturation prediction.
- Atmospheric tide modeling.
- Environmental signal processing.
- Unified weather intelligence engine.
- Live telemetry integration.
- Production weather API.
- Weather report caching.
- Analytical quality assessment.

Scientific validation of experimental models remains ongoing.

### Next Software Milestone

**Phase 13 - Weather Intelligence Dashboard**

Development shall begin with dashboard architecture and
visual design review before frontend implementation.

Proposed dashboard areas include:

1. Environmental overview.
2. Atmospheric intelligence.
3. Environmental risks.
4. Advanced analytics.
5. System health and diagnostics.

Preserve the existing dark green VaporGrow visual identity.

Preserve existing environmental monitoring and historical
visualization capabilities.

Use the unified weather API as the authoritative analytical source.

Dashboard architecture and visual design require project owner
approval before implementation begins.

### Hardware Development

Outdoor hardware development remains an active v0.6 objective.

Follow the incremental outdoor sensor development stages
defined in Section 10.

### Future Research Areas

- Weather-aware irrigation.
- Liquid fertilizer dispensing.
- Garden video streaming.
- Scheduled image capture.
- Seasonal time-lapse photography.
- Environmental and image data correlation.
- Plant health analysis.
- Computer vision.
- Predictive garden management.
- Long-duration atmospheric modeling.
- Environmental sensor characterization.

The roadmap is not authorization to independently implement
future capabilities.

## 16. Documentation

Maintain documentation consistent with actual implemented behavior.

Update relevant documentation when modifying:

- Public interfaces.
- Mathematical models.
- Configuration requirements.
- Database schemas.
- Hardware interfaces.
- Operational procedures.
- User-visible functionality.

Clearly distinguish:

- Implemented capabilities.
- Experimental capabilities.
- Proposed capabilities.
- Known limitations.

Do not fabricate implementation status, test results,
performance measurements, or validation evidence.

Historical verification baselines shall be identified as such.

Do not assume historical test counts or performance measurements
remain representative of the current implementation.

## 17. Engineering Completion Report

At the conclusion of each development assignment, provide an
engineering summary containing:

### Objective

Describe the requested engineering change.

### Implementation

Summarize the completed modifications.

### Files Modified

Identify affected files and their purpose.

### Verification

Report:

- Tests executed.
- Tests passed.
- Tests failed.
- Tests not executed.
- Verification limitations.

### Engineering Considerations

Identify:

- Assumptions.
- Known limitations.
- Regression risks.
- Security implications.
- Operational implications.
- Unresolved issues.

### Recommended Follow-On Work

Identify relevant future improvements without implementing
them outside the authorized scope.

## 18. Final Authority

The project owner retains final authority over:

- Engineering requirements.
- Architectural decisions.
- Roadmap changes.
- Hardware selection.
- Scientific model acceptance.
- Pull request approval.
- Release approval.
- Operational deployment.

When significant engineering ambiguity exists, identify the
available options and request direction rather than making
irreversible assumptions.

## 19. Current Engineering Baseline

Baseline established November 27, 2026.

| Item | Baseline |
|---|---|
| Integration branch | main |
| Weather backend merge commit | 058ce9d |
| Development version | v0.6-dev |
| Weather engine version | 0.1.0 |
| Weather report schema version | 1.0.0 |
| Automated regression tests | 335 passing |
| Weather backend | Operational |
| Production weather API | Operational |
| Advanced weather dashboard | Pending |
| Outdoor scientific validation | Pending |
| Operational tide compensation | Disabled |

These values describe a verified historical engineering baseline.

Inspect the current repository and execute applicable tests
rather than assuming these values remain current.

### Current Weather API

The unified weather report is available through:

```text
GET /api/weather?sensor_id=vg-001
```

Preserve compatibility with the existing application endpoints:

```text
POST /api/readings
GET  /api/readings
GET  /api/sensors
GET  /api/history
GET  /api/weather
GET  /dashboard
```

The weather report contains metadata, analytical sections,
and diagnostics.

### Weather Report Sections

The current report contains ten analytical sections:

- current_conditions
- thermodynamics
- pressure_intelligence
- forecast
- environmental_risks
- atmospheric_dynamics
- saturation_prediction
- atmospheric_tides
- signal_intelligence
- data_quality

Analytical sections contain:

- Status.
- Data.
- Warnings.
- Experimental designation.

Supported analytical section statuses include:

- not_evaluated
- ok
- partial
- insufficient_data
- invalid_data
- stale_data
- unavailable
- disabled
- error

Consumers shall handle these statuses explicitly.

Do not assume every analytical section contains available data.

Preserve the distinction between HTTP request success and
analytical capability availability.

### Weather Report Caching

Current default cache configuration:

| Parameter | Value |
|---|---|
| Time to live | 60 seconds |
| Maximum entries | 32 |
| Historical retrieval window | 720 hours |

Preserve cache isolation by sensor and analytical configuration.

Cached weather reports represent analytical snapshots and
may not contain the latest ingested observation.

Do not present cached report generation timestamps as
live observation timestamps.

Do not admit reports containing analytical errors or
non-finite JSON values into the cache.

Preserve thread safety and bounded cache resource consumption.

### Current Technical Constraints

- Atmospheric mathematics uses the Python standard library.
- Environmental signal processing uses the Python standard library.
- NumPy and SciPy are not currently required.
- The operational database uses SQLite.
- The application uses FastAPI and Uvicorn.
- The dashboard uses HTML, CSS, JavaScript, and Chart.js.
- The operational application is managed through systemd.
- The current sensor reporting interval is approximately five minutes.
- Atmospheric tide compensation remains disabled.

Do not introduce new dependencies or replace established
technologies without an engineering justification and approval.

### Existing Release Tags

The established release tags are:

- v0.3
- v0.4
- v0.5

Preserve these release baselines.

Do not create additional release tags without project owner
authorization.

## 20. Agent Authorization Boundaries

Agents may independently perform activities within the
explicitly authorized assignment scope, including:

- Inspecting repository source code.
- Reviewing project documentation.
- Analyzing existing architecture.
- Identifying defects and regression risks.
- Implementing approved requirements.
- Adding or updating appropriate automated tests.
- Executing tests in isolated development environments.
- Updating documentation associated with approved changes.
- Reporting engineering findings and recommendations.

Explicit project owner authorization is required before:

- Expanding the requested engineering scope.
- Changing architectural boundaries.
- Introducing new external dependencies.
- Changing database schemas.
- Changing public API contracts.
- Changing weather report schema contracts.
- Changing scientific model assumptions.
- Enabling operational atmospheric tide compensation.
- Changing hardware interfaces or communication protocols.
- Implementing autonomous physical control.
- Changing roadmap priorities or release criteria.
- Modifying agent authorization restrictions.
- Merging changes into main.
- Pushing directly to main.
- Deleting branches or release tags.
- Creating software releases.
- Deploying to production.
- Restarting operational services.
- Modifying operational data or infrastructure.

Authorization to implement a capability does not imply
authorization to deploy, release, or operate that capability.

These authorization boundaries supplement the restrictions
defined throughout this document.

When instructions overlap, preserve the more restrictive
operational, security, scientific, or configuration management
requirement unless the project owner explicitly directs otherwise.

---

**VaporGrow — Observe. Understand. Automate.**

**VaporWare Labs | VW4E**
EOF
