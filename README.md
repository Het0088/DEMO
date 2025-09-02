# AI-Powered Train Traffic Control System (SIH25022)

## Overview

An intelligent decision-support system for railway section controllers that optimizes train precedence and crossings to maximize throughput and minimize travel time using AI and operations research techniques.

## Features

- **Real-time Optimization**: Dynamic train scheduling with constraint satisfaction
- **AI-Powered Decision Making**: Machine learning models for traffic prediction and optimization
- **What-if Analysis**: Scenario simulation for different routing strategies
- **Interactive Dashboard**: User-friendly interface for section controllers
- **API Integration**: Seamless integration with existing railway systems
- **Performance Monitoring**: Real-time KPIs and analytics

## System Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   Web Interface │    │   API Gateway    │    │  External APIs  │
│   (Streamlit)   │◄──►│   (FastAPI)      │◄──►│ (TMS, Signals)  │
└─────────────────┘    └──────────────────┘    └─────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Core Engine                                  │
├─────────────────┬─────────────────┬─────────────────────────────┤
│ Optimization    │ ML Models       │ Simulation Engine           │
│ Engine          │ - Delay Predict │ - What-if Analysis          │
│ - OR-Tools      │ - Traffic Pred  │ - Scenario Testing          │
│ - Constraints   │ - Priority ML   │ - Performance Metrics       │
└─────────────────┴─────────────────┴─────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Data Layer                                   │
├─────────────────┬─────────────────┬─────────────────────────────┤
│ Real-time Data  │ Historical Data │ Configuration               │
│ - Train Status  │ - Performance   │ - Network Topology          │
│ - Track Status  │ - Patterns      │ - Business Rules            │
│ - Weather       │ - Incidents     │ - Train Priorities          │
└─────────────────┴─────────────────┴─────────────────────────────┘
```

## Quick Start

1. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Start the System**
   ```bash
   # Start the API server
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   
   # Start the web interface (in another terminal)
   streamlit run dashboard/main.py --server.port 8501
   ```

3. **Access the System**
   - Web Dashboard: http://localhost:8501
   - API Documentation: http://localhost:8000/docs

## Usage

### For Section Controllers

1. **Real-time Monitoring**: View current train positions and track status
2. **Decision Support**: Get AI-powered recommendations for train precedence
3. **What-if Analysis**: Simulate different scenarios before making decisions
4. **Override Capability**: Manual override with explanation tracking

### For System Administrators

1. **Performance Monitoring**: Track KPIs and system performance
2. **Configuration Management**: Update network topology and business rules
3. **Audit Trails**: Review decision history and system performance

## Key Components

- `app/`: Core application logic and APIs
- `models/`: Machine learning models and optimization algorithms
- `dashboard/`: Streamlit-based user interface
- `data/`: Data models and database management
- `simulation/`: What-if analysis and scenario testing
- `integration/`: External system integrations

## Performance Metrics

- **Throughput**: Trains per hour through section
- **Punctuality**: On-time performance percentage
- **Average Delay**: Mean delay per train
- **Track Utilization**: Percentage of track capacity used
- **Conflict Resolution**: Time to resolve scheduling conflicts

## Contributing

This system is designed for the Smart India Hackathon 2025 - Problem Statement SIH25022 for the Ministry of Railways.

## License

Proprietary - Ministry of Railways, Government of India