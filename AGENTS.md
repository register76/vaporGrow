# VaporGrow — Engineering Agent Instructions

## 1. Project Identity

- **Project:** VaporGrow
- **Organization:** VaporWare Labs
- **Mission:** Environmental monitoring, weather intelligence, and intelligent garden automation.
- **Tagline:** Observe. Understand. Automate.
- **Repository:** register76/vaporGrow
- **Development philosophy:** Incremental, disciplined engineering.

VaporGrow is a self-hosted engineering platform that combines embedded environmental sensors, atmospheric modeling, environmental signal processing, historical telemetry analysis, and garden automation.

Treat VaporGrow as a long-term engineering project rather than a disposable prototype.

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

Avoid unnecessary dependencies, architectural changes, and speculative functionality.

Do not implement capabilities outside the requested scope without explicit authorization.

## 3. Development Workflow

Before modifying software:

1. Review the repository structure.
2. Review README.md and AGENTS.md.
3. Identify the current development branch.
4. Understand the existing implementation.
5. Review relevant automated tests.
6. Establish the scope of the requested change.
7. Identify potential regression risks.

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

Do not claim successful verification unless the applicable tests were actually executed and passed.

## 4. Software Architecture

Maintain clear separation between the following software components.

### main.py

Responsible for:

- Server application functionality.
- Telemetry ingestion.
- API services.
- Application orchestration.
- Database interaction.

Avoid embedding complex atmospheric or signal processing algorithms directly in this module.

### weather_intelligence.py

Responsible for:

- Atmospheric calculations.
- Weather forecasting algorithms.
- Environmental risk assessment.
- Atmospheric pressure analysis.
- Atmospheric modeling.

Maintain independently testable calculation functions wherever practical.

### signal_processing.py

Responsible for:

- Environmental signal processing.
- Statistical analysis.
- Telemetry quality assessment.
- Signal validation and characterization.

Keep signal processing algorithms independent of presentation-layer functionality.

### static/

Responsible for:

- Dashboard presentation.
- User interaction.
- Environmental data visualization.

Avoid duplicating authoritative scientific calculations in the browser.

### tests/

Responsible for automated software verification.

Maintain tests alongside the capabilities they verify.

## 5. Scientific and Mathematical Integrity

Weather intelligence and signal processing algorithms shall be treated as engineering models.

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

Where practical, reference established scientific literature or authoritative technical documentation.

Do not invent scientific constants, equations, references, or empirical relationships.

Distinguish measured quantities from calculated quantities, estimated quantities, and predicted quantities.

Do not represent an experimental forecasting model as a validated operational forecasting capability without supporting evidence.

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

Data quality assessments should communicate uncertainty rather than imply unsupported measurement accuracy.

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

Convert to user-preferred display units at the presentation boundary where practical.

Do not change existing unit conventions or API contracts without evaluating compatibility and obtaining approval when necessary.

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

Where possible, verify analytical results against independently calculated reference values.

Tests shall be deterministic and shall not depend on live sensors, production databases, external network services, or the current system time unless explicitly designed as integration tests.

Do not weaken, remove, or bypass existing tests merely to obtain a passing result.

Report existing test failures separately from failures introduced by the current change.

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

Database schema changes require consideration of backward compatibility, migration procedures, backup requirements, and recovery procedures.

Use isolated or temporary databases for automated testing.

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

Do not assume proposed hardware has been purchased, installed, or validated.

Document electrical assumptions, voltage requirements, and interface requirements.

Changes affecting sensor firmware or communication protocols shall consider compatibility with existing deployed sensor nodes.

## 11. Automation and Safety

Future VaporGrow capabilities may include irrigation control, fertilizer dispensing, and other physical automation.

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

Do not implement autonomous physical control without explicit authorization and appropriate verification.

Do not assume network connectivity is sufficient to guarantee safe actuator operation.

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

Do not disable authentication, certificate validation, or security controls merely to simplify implementation.

Treat externally supplied telemetry and user inputs as potentially invalid or untrusted.

Identify security implications associated with new dependencies, interfaces, and remote access capabilities.

## 13. Git and Configuration Management

Preserve existing Git history and release tags.

Agents shall:

- Work on an explicitly authorized development branch.
- Use descriptive commit messages.
- Keep commits focused on related engineering changes.
- Preserve existing release baselines.
- Review changes before committing.
- Identify any unintended modifications.

Agents shall not, without explicit authorization:

- Push directly to main.
- Force-push branches.
- Rewrite published Git history.
- Delete branches.
- Delete or modify release tags.
- Merge pull requests.
- Create new software releases.
- Change repository visibility or permissions.

Use pull requests for review and integration when requested.

## 14. Operational Environment

VaporGrow operates on VaporCore, the VaporWare Labs virtualized computing infrastructure.

Development and operational environments shall be treated as separate logical environments, even when hosted on the same virtual machine.

Agents shall not, without explicit authorization:

- Deploy software to VaporCore.
- Restart operational services.
- Modify systemd configuration.
- Modify firewall or network configuration.
- Modify production environment variables.
- Install system-wide dependencies.
- Access operational credentials.
- Interrupt sensor data collection.

Successful software development does not constitute authorization to deploy.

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

Weather intelligence and environmental signal processing are active development areas.

Future research areas include:

- Weather-aware irrigation.
- Liquid fertilizer dispensing.
- Garden video streaming.
- Scheduled image capture.
- Seasonal time-lapse photography.
- Plant health analysis.
- Computer vision.
- Predictive garden management.

The roadmap is not authorization to independently implement future capabilities.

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

Do not fabricate implementation status, test results, performance measurements, or validation evidence.

## 17. Engineering Completion Report

At the conclusion of each development assignment, provide an engineering summary containing:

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

Identify relevant future improvements without implementing them outside the authorized scope.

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

When significant engineering ambiguity exists, identify the available options and request direction rather than making irreversible assumptions.

---

**VaporGrow — Observe. Understand. Automate.**

**VaporWare Labs | VW4E**
