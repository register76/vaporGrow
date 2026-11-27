# 🌱 VaporGrow

**Environmental Monitoring, Weather Intelligence & Intelligent Garden Automation**

A VaporWare Labs engineering project.

![Version](https://img.shields.io/badge/version-v0.6--dev-green)
![Python](https://img.shields.io/badge/Python-3-blue)
![Platform](https://img.shields.io/badge/platform-Linux-orange)
![Status](https://img.shields.io/badge/status-Active_Development-brightgreen)

## Overview

VaporGrow is a self-hosted environmental monitoring and garden automation platform designed to collect, process, analyze, and visualize environmental telemetry.

The platform combines low-power embedded sensors, atmospheric modeling, environmental signal processing, and a centralized web-based dashboard.

VaporGrow is being developed incrementally, beginning with environmental monitoring and progressing toward intelligent, autonomous garden management.

## Project Objectives

- Develop a modular environmental monitoring platform.
- Support distributed, low-power wireless sensor nodes.
- Transform raw environmental telemetry into actionable intelligence.
- Implement scientifically grounded atmospheric calculations.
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
     +---------------------+
     |   VaporGrow Server  |
     |                     |
     | Telemetry Ingestion |
     | Data Validation     |
     | Signal Processing   |
     | Weather Intelligence|
     | SQLite Storage      |
     +----------+----------+
                |
                v
        Web-Based Dashboard
                |
                v
              User
```

The VaporGrow server is hosted on VaporCore, the VaporWare Labs virtualized computing infrastructure.

## Current Capabilities

### Environmental Monitoring

- Temperature measurement
- Relative humidity measurement
- Atmospheric pressure measurement
- Historical telemetry storage
- Multiple sensor support
- Sensor discovery
- Sensor health monitoring
- Configurable sensor reporting intervals
- Low-power sensor reporting support

### Weather Intelligence

The weather intelligence subsystem implements atmospheric calculations and analytical models, including:

- Dew point calculation
- Vapor pressure deficit
- Sea-level pressure compensation
- Least-squares pressure trend estimation
- Pressure tendency classification
- Zambretti weather forecasting
- Condensation risk assessment
- Fog and saturation potential analysis
- Historical saturation prediction
- Rapid atmospheric change detection
- Atmospheric disturbance detection
- Atmospheric tide modeling
- Harmonic pressure compensation
- Statistical model fit assessment

### Environmental Signal Processing

The signal processing subsystem provides a foundation for improving the quality and interpretation of environmental telemetry.

Current development includes:

- Telemetry validation
- Environmental signal analysis
- Statistical assessment
- Integrated telemetry quality assessment

### Web Dashboard

The VaporGrow dashboard provides:

- Current environmental conditions
- Sensor selection
- Sensor online status
- Historical temperature visualization
- Historical humidity visualization
- Historical atmospheric pressure visualization
- Configurable historical display periods

Integration of the advanced weather intelligence calculations into the dashboard is an ongoing development objective.

## Hardware

### Current Sensor Platform

| Component | Description |
|---|---|
| Microcontroller | ESP32 |
| Environmental sensor | BME280 |
| Communication | Wi-Fi |
| Power management | ESP32 deep sleep |
| Server | VaporCore virtual machine |

### Planned Hardware Extensions

- Solar charging system
- Rechargeable battery power
- Outdoor environmental enclosure
- Solar radiation shield
- Soil moisture sensors
- Rainfall measurement
- Irrigation control valves
- Liquid fertilizer dispensing
- Garden camera
- Battery and power monitoring

## Software Technology

| Technology | Application |
|---|---|
| Python | Server application and analytical models |
| SQLite | Environmental telemetry storage |
| JavaScript | Dashboard functionality |
| Chart.js | Historical data visualization |
| HTML/CSS | Web interface |
| ESP32 / Arduino | Embedded sensor firmware |
| Git | Software configuration management |
| GitHub | Centralized source control |
| Linux | Server operating environment |
| Proxmox VE | Virtualized infrastructure |

## Repository Structure

```text
vaporGrow/
├── main.py
├── weather_intelligence.py
├── signal_processing.py
├── requirements.txt
├── static/
│   ├── index.html
│   ├── dashboard.js
│   └── style.css
├── tests/
├── .gitignore
├── LICENSE
└── README.md
```

### Module Responsibilities

| Module | Responsibility |
|---|---|
| `main.py` | Server application, telemetry ingestion, and API services |
| `weather_intelligence.py` | Atmospheric calculations and weather intelligence |
| `signal_processing.py` | Environmental signal processing and telemetry quality assessment |
| `static/` | Web dashboard and visualization |
| `tests/` | Automated software verification |

Operational databases, virtual environments, credentials, and generated Python files are excluded from source control.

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

### Software Verification

The project maintains automated unit tests covering atmospheric calculations, environmental signal processing, forecasting, and telemetry validation.

Tests are maintained in the `tests/` directory.

## Development Philosophy

VaporGrow follows an incremental engineering development approach:

1. Establish functional requirements.
2. Develop modular implementations.
3. Implement automated verification.
4. Validate functionality.
5. Integrate capabilities.
6. Establish stable software baselines.
7. Deploy and evaluate operational performance.

The project emphasizes:

- Modular architecture
- Mathematical correctness
- Numerical stability
- Traceable software changes
- Automated regression testing
- Operational reliability
- Separation of application code and operational data
- Incremental capability development

## Development Roadmap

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

## Infrastructure

VaporGrow is part of the VaporWare Labs technology ecosystem.

The application is designed to operate on VaporCore infrastructure while maintaining independence from proprietary cloud-based environmental monitoring services.

## License

VaporGrow is distributed under the terms defined in the `LICENSE` file.

## About VaporWare Labs

VaporWare Labs is an independent engineering and technology development initiative exploring embedded systems, automation, software engineering, intelligent systems, and self-hosted computing infrastructure.

Website: https://vaporwarelabs.org

---

**VaporGrow — Observe. Understand. Automate.**

**VaporWare Labs | VW4E**
