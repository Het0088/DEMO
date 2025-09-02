# API Documentation

## AI-Powered Train Traffic Control System API

This document provides comprehensive documentation for the REST API endpoints of the train traffic control system.

**Base URL**: `http://your-server:8000`
**API Version**: v1.0.0
**Authentication**: Bearer Token

## Table of Contents

1. [Authentication](#authentication)
2. [Train Management](#train-management)
3. [Optimization](#optimization)
4. [Decision Support](#decision-support)
5. [Performance Monitoring](#performance-monitoring)
6. [Simulation](#simulation)
7. [System Management](#system-management)
8. [WebSocket API](#websocket-api)
9. [Error Handling](#error-handling)
10. [Rate Limiting](#rate-limiting)

## Authentication

### Overview
The API uses Bearer token authentication. Include the token in the Authorization header for all requests.

```http
Authorization: Bearer your_access_token_here
```

### Get Access Token
```http
POST /auth/token
Content-Type: application/json

{
  "username": "controller_id",
  "password": "password"
}
```

**Response:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 3600,
  "user_id": "controller_1",
  "role": "section_controller",
  "sections": ["section_1", "section_2"]
}
```

## Train Management

### Get All Trains

**GET** `/trains`

Retrieve a list of all trains with optional filtering.

**Query Parameters:**
- `status` (optional): Filter by train status (`scheduled`, `running`, `delayed`, `held`, `completed`)
- `type` (optional): Filter by train type (`express`, `local`, `freight`, `special`, `maintenance`)
- `section_id` (optional): Filter by section ID
- `limit` (optional): Maximum number of results (default: 100)
- `offset` (optional): Number of results to skip (default: 0)

**Example Request:**
```http
GET /trains?status=running&type=express&limit=50
Authorization: Bearer your_token_here
```

**Response:**
```json
{
  "trains": [
    {
      "id": "TRN001",
      "number": "12345",
      "name": "Rajdhani Express",
      "type": "express",
      "priority": 2,
      "status": "running",
      "current_station": "STN001",
      "destination_station": "STN003",
      "scheduled_arrival": "2024-01-15T14:30:00Z",
      "actual_arrival": null,
      "scheduled_departure": "2024-01-15T14:35:00Z",
      "actual_departure": "2024-01-15T14:37:00Z",
      "delay_minutes": 2,
      "speed_kmh": 120,
      "length_meters": 400,
      "weight_tons": 1000
    }
  ],
  "total": 1,
  "limit": 50,
  "offset": 0
}
```

### Get Single Train

**GET** `/trains/{train_id}`

Retrieve detailed information about a specific train.

**Path Parameters:**
- `train_id` (required): Unique train identifier

**Example Request:**
```http
GET /trains/TRN001
Authorization: Bearer your_token_here
```

**Response:**
```json
{
  "id": "TRN001",
  "number": "12345",
  "name": "Rajdhani Express",
  "type": "express",
  "priority": 2,
  "status": "running",
  "current_station": "STN001",
  "destination_station": "STN003",
  "scheduled_arrival": "2024-01-15T14:30:00Z",
  "actual_arrival": null,
  "scheduled_departure": "2024-01-15T14:35:00Z",
  "actual_departure": "2024-01-15T14:37:00Z",
  "delay_minutes": 2,
  "speed_kmh": 120,
  "length_meters": 400,
  "weight_tons": 1000,
  "route": {
    "stations": ["STN001", "STN002", "STN003"],
    "distances": [0, 15.5, 37.8],
    "scheduled_times": [
      "2024-01-15T14:00:00Z",
      "2024-01-15T14:15:00Z",
      "2024-01-15T14:30:00Z"
    ]
  }
}
```

### Create Train

**POST** `/trains`

Create a new train entry in the system.

**Request Body:**
```json
{
  "number": "54321",
  "name": "Express Special",
  "type": "express",
  "priority": 2,
  "current_station": "STN001",
  "destination_station": "STN005",
  "scheduled_arrival": "2024-01-15T16:30:00Z",
  "scheduled_departure": "2024-01-15T16:35:00Z",
  "speed_kmh": 100,
  "length_meters": 350,
  "weight_tons": 800
}
```

**Response:**
```json
{
  "id": "TRN002",
  "number": "54321",
  "name": "Express Special",
  "type": "express",
  "priority": 2,
  "status": "scheduled",
  "current_station": "STN001",
  "destination_station": "STN005",
  "scheduled_arrival": "2024-01-15T16:30:00Z",
  "actual_arrival": null,
  "scheduled_departure": "2024-01-15T16:35:00Z",
  "actual_departure": null,
  "delay_minutes": 0,
  "speed_kmh": 100,
  "length_meters": 350,
  "weight_tons": 800
}
```

### Update Train

**PUT** `/trains/{train_id}`

Update an existing train's information.

**Path Parameters:**
- `train_id` (required): Unique train identifier

**Request Body:**
```json
{
  "status": "delayed",
  "delay_minutes": 15,
  "current_station": "STN002",
  "speed_kmh": 80
}
```

**Response:**
```json
{
  "id": "TRN001",
  "number": "12345",
  "name": "Rajdhani Express",
  "type": "express",
  "priority": 2,
  "status": "delayed",
  "current_station": "STN002",
  "destination_station": "STN003",
  "scheduled_arrival": "2024-01-15T14:30:00Z",
  "actual_arrival": null,
  "scheduled_departure": "2024-01-15T14:35:00Z",
  "actual_departure": null,
  "delay_minutes": 15,
  "speed_kmh": 80,
  "length_meters": 400,
  "weight_tons": 1000
}
```

## Optimization

### Optimize Section Schedule

**POST** `/optimize/schedule`

Run optimization algorithm for a specific section.

**Query Parameters:**
- `section_id` (required): Section identifier
- `time_horizon_hours` (optional): Optimization time horizon in hours (default: 4)

**Example Request:**
```http
POST /optimize/schedule?section_id=section_1&time_horizon_hours=6
Authorization: Bearer your_token_here
```

**Response:**
```json
{
  "timestamp": "2024-01-15T14:00:00Z",
  "section_id": "section_1",
  "optimized_schedule": {
    "TRN001": {
      "arrival": 45,
      "departure": 50,
      "delay": 5
    },
    "TRN002": {
      "arrival": 120,
      "departure": 125,
      "delay": 0
    }
  },
  "expected_throughput": 12.5,
  "expected_delays": {
    "TRN001": 5,
    "TRN002": 0
  },
  "confidence_score": 0.85,
  "computation_time_ms": 1250.5,
  "constraints_satisfied": ["capacity", "safety", "priority"],
  "constraints_violated": []
}
```

### Get AI Recommendations

**GET** `/optimize/recommendations/{section_id}`

Get AI-powered recommendations for a section.

**Path Parameters:**
- `section_id` (required): Section identifier

**Example Request:**
```http
GET /optimize/recommendations/section_1
Authorization: Bearer your_token_here
```

**Response:**
```json
{
  "delay_predictions": {
    "TRN001": 7.5,
    "TRN002": 2.1,
    "TRN003": 18.3
  },
  "congestion_level": "medium",
  "optimized_train_order": ["TRN001", "TRN002", "TRN003"],
  "recommendations": [
    "Consider rerouting freight trains during peak hours",
    "Implement holding strategy for local trains",
    "Monitor weather conditions for potential delays"
  ],
  "confidence_score": 0.78,
  "analysis_timestamp": "2024-01-15T14:00:00Z"
}
```

## Decision Support

### Record Decision

**POST** `/decisions`

Record a traffic control decision made by a controller.

**Request Body:**
```json
{
  "train_id": "TRN001",
  "action": "proceed",
  "reason": "Clear path ahead with low delay prediction",
  "override_ai": false
}
```

**Response:**
```json
{
  "id": "DEC001",
  "timestamp": "2024-01-15T14:05:00Z",
  "controller_id": "controller_1",
  "train_id": "TRN001",
  "action": "proceed",
  "reason": "Clear path ahead with low delay prediction",
  "expected_impact": "Minimal delay increase",
  "confidence_score": 0.85,
  "is_ai_recommended": true,
  "is_overridden": false,
  "override_reason": null
}
```

### Get Decision History

**GET** `/decisions`

Retrieve decision history with optional filtering.

**Query Parameters:**
- `train_id` (optional): Filter by train ID
- `controller_id` (optional): Filter by controller ID
- `start_date` (optional): Start date filter (ISO format)
- `end_date` (optional): End date filter (ISO format)
- `limit` (optional): Maximum number of results (default: 100)

**Example Request:**
```http
GET /decisions?controller_id=controller_1&limit=20
Authorization: Bearer your_token_here
```

**Response:**
```json
{
  "decisions": [
    {
      "id": "DEC001",
      "timestamp": "2024-01-15T14:05:00Z",
      "controller_id": "controller_1",
      "train_id": "TRN001",
      "action": "proceed",
      "reason": "Clear path ahead with low delay prediction",
      "expected_impact": "Minimal delay increase",
      "confidence_score": 0.85,
      "is_ai_recommended": true,
      "is_overridden": false,
      "override_reason": null
    }
  ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```

## Performance Monitoring

### Get Performance Metrics

**GET** `/metrics/performance/{section_id}`

Retrieve performance metrics for a section.

**Path Parameters:**
- `section_id` (required): Section identifier

**Query Parameters:**
- `hours` (optional): Number of hours of history to include (default: 24)

**Example Request:**
```http
GET /metrics/performance/section_1?hours=48
Authorization: Bearer your_token_here
```

**Response:**
```json
{
  "metrics": [
    {
      "timestamp": "2024-01-15T14:00:00Z",
      "section_id": "section_1",
      "throughput_trains_per_hour": 12.5,
      "average_delay_minutes": 8.2,
      "on_time_performance": 0.785,
      "track_utilization": 0.653,
      "conflicts_resolved": 3,
      "average_resolution_time": 4.5
    }
  ],
  "summary": {
    "avg_throughput": 11.8,
    "avg_delay": 9.1,
    "avg_otp": 0.76,
    "trend": "stable"
  }
}
```

### Get KPI Dashboard

**GET** `/metrics/kpi/{section_id}`

Get comprehensive KPI dashboard data.

**Path Parameters:**
- `section_id` (required): Section identifier

**Example Request:**
```http
GET /metrics/kpi/section_1
Authorization: Bearer your_token_here
```

**Response:**
```json
{
  "current_throughput": 12.5,
  "average_delay": 8.2,
  "on_time_performance": 0.785,
  "track_utilization": 0.653,
  "trends": {
    "throughput_trend": "stable",
    "delay_trend": "increasing",
    "otp_trend": "decreasing"
  },
  "alerts": [
    {
      "level": "warning",
      "metric": "average_delay",
      "message": "Average delay exceeding target threshold",
      "threshold": 10.0,
      "current_value": 8.2
    }
  ],
  "targets": {
    "throughput": 15.0,
    "average_delay": 5.0,
    "on_time_performance": 0.85,
    "track_utilization": 0.75
  }
}
```

## Simulation

### Run What-If Simulation

**POST** `/simulation/what-if`

Execute a what-if scenario simulation.

**Request Body:**
```json
{
  "scenario_type": "delay_impact",
  "parameters": {
    "time_horizon_hours": 4,
    "disruptions": [
      {
        "type": "delay",
        "train_id": "TRN001",
        "delay_minutes": 20
      }
    ]
  },
  "trains": [
    {
      "id": "TRN001",
      "number": "12345",
      "type": "express",
      "priority": 2,
      "scheduled_arrival": "2024-01-15T14:30:00Z",
      "scheduled_departure": "2024-01-15T14:35:00Z"
    }
  ]
}
```

**Response:**
```json
{
  "scenario_id": "scenario_1642248000",
  "scenario_type": "delay_impact",
  "success": true,
  "simulation_result": {
    "baseline_scenario": {
      "performance_summary": {
        "throughput": 12.5,
        "average_delay": 8.2,
        "total_delays": 82,
        "conflicts_count": 3
      }
    },
    "test_scenario": {
      "performance_summary": {
        "throughput": 10.8,
        "average_delay": 12.7,
        "total_delays": 127,
        "conflicts_count": 5
      }
    },
    "impact_analysis": {
      "throughput_change": -1.7,
      "average_delay_change": 4.5,
      "total_delay_change": 45,
      "impact_severity": "medium"
    },
    "recommendations": [
      "Consider implementing holding strategies",
      "Activate alternative routing for freight trains"
    ]
  },
  "timestamp": "2024-01-15T14:00:00Z"
}
```

## System Management

### System Health

**GET** `/health`

Get system health status.

**Example Request:**
```http
GET /health
```

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2024-01-15T14:00:00Z",
  "version": "1.0.0",
  "components": {
    "database": "healthy",
    "ml_models": "healthy",
    "external_apis": "healthy",
    "websocket": "healthy"
  },
  "metrics": {
    "uptime_seconds": 86400,
    "memory_usage_mb": 512,
    "cpu_usage_percent": 25.5,
    "active_connections": 15
  },
  "models_loaded": {
    "delay_predictor": true,
    "traffic_analyzer": true,
    "priority_optimizer": true
  }
}
```

### System Status

**GET** `/status`

Get detailed system status information.

**Example Request:**
```http
GET /status
Authorization: Bearer your_token_here
```

**Response:**
```json
{
  "system_status": "operational",
  "active_sections": ["section_1", "section_2", "section_3"],
  "connected_users": 8,
  "active_trains": 25,
  "pending_decisions": 3,
  "system_load": {
    "cpu_percent": 25.5,
    "memory_percent": 45.2,
    "disk_percent": 12.8
  },
  "external_systems": {
    "tms": "connected",
    "signaling": "connected",
    "weather": "connected",
    "passenger_info": "degraded"
  },
  "last_optimization": "2024-01-15T13:55:00Z",
  "next_scheduled_optimization": "2024-01-15T14:00:00Z"
}
```

## WebSocket API

### Connection

**WebSocket** `/ws`

Establish WebSocket connection for real-time updates.

**Connection URL:**
```
ws://your-server:8000/ws?token=your_access_token&section_id=section_1
```

### Message Types

#### Incoming Messages (Client to Server)

**Subscribe to Section:**
```json
{
  "type": "subscribe_section",
  "section_id": "section_1"
}
```

**Unsubscribe from Section:**
```json
{
  "type": "unsubscribe_section"
}
```

**Request Status:**
```json
{
  "type": "request_status"
}
```

**Ping:**
```json
{
  "type": "ping",
  "timestamp": "2024-01-15T14:00:00Z"
}
```

#### Outgoing Messages (Server to Client)

**Train Update:**
```json
{
  "type": "train_update",
  "data": {
    "train_id": "TRN001",
    "status": "delayed",
    "delay_minutes": 10,
    "current_station": "STN002"
  },
  "timestamp": "2024-01-15T14:00:00Z"
}
```

**Optimization Result:**
```json
{
  "type": "optimization_result",
  "section_id": "section_1",
  "data": {
    "expected_throughput": 12.5,
    "optimization_time_ms": 1250
  },
  "timestamp": "2024-01-15T14:00:00Z"
}
```

**Alert:**
```json
{
  "type": "alert",
  "alert_type": "delay_threshold_exceeded",
  "message": "Train TRN001 delay exceeds 15 minutes",
  "severity": "warning",
  "section_id": "section_1",
  "timestamp": "2024-01-15T14:00:00Z"
}
```

**System Status:**
```json
{
  "type": "system_status",
  "data": {
    "total_connections": 15,
    "active_trains": 25,
    "system_health": "good"
  },
  "timestamp": "2024-01-15T14:00:00Z"
}
```

## Error Handling

### HTTP Status Codes

- **200 OK**: Request successful
- **201 Created**: Resource created successfully
- **400 Bad Request**: Invalid request parameters
- **401 Unauthorized**: Authentication required
- **403 Forbidden**: Access denied
- **404 Not Found**: Resource not found
- **422 Unprocessable Entity**: Validation error
- **429 Too Many Requests**: Rate limit exceeded
- **500 Internal Server Error**: Server error
- **503 Service Unavailable**: System temporarily unavailable

### Error Response Format

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Invalid train status provided",
    "details": {
      "field": "status",
      "provided_value": "invalid_status",
      "allowed_values": ["scheduled", "running", "delayed", "held", "completed"]
    },
    "timestamp": "2024-01-15T14:00:00Z",
    "request_id": "req_12345"
  }
}
```

### Common Error Codes

- `AUTHENTICATION_FAILED`: Invalid or expired token
- `AUTHORIZATION_DENIED`: Insufficient permissions
- `VALIDATION_ERROR`: Request validation failed
- `RESOURCE_NOT_FOUND`: Requested resource doesn't exist
- `CONFLICT`: Resource conflict (e.g., duplicate train number)
- `EXTERNAL_SERVICE_ERROR`: External system integration failure
- `OPTIMIZATION_FAILED`: Optimization algorithm failure
- `RATE_LIMIT_EXCEEDED`: Too many requests
- `SYSTEM_UNAVAILABLE`: System maintenance or overload

## Rate Limiting

### Limits

- **Authentication**: 10 requests per minute
- **Train Operations**: 100 requests per minute
- **Optimization**: 10 requests per minute
- **Monitoring**: 200 requests per minute
- **WebSocket**: 1000 messages per minute

### Headers

Rate limit information is included in response headers:

```http
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1642248060
```

### Rate Limit Exceeded Response

```json
{
  "error": {
    "code": "RATE_LIMIT_EXCEEDED",
    "message": "Rate limit exceeded. Try again in 60 seconds.",
    "retry_after": 60,
    "limit": 100,
    "window": 60
  }
}
```

## SDK and Examples

### Python SDK Example

```python
import requests
from datetime import datetime

class TrafficControlAPI:
    def __init__(self, base_url, token):
        self.base_url = base_url
        self.headers = {
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json'
        }
    
    def get_trains(self, status=None, section_id=None):
        params = {}
        if status:
            params['status'] = status
        if section_id:
            params['section_id'] = section_id
        
        response = requests.get(
            f'{self.base_url}/trains',
            headers=self.headers,
            params=params
        )
        return response.json()
    
    def optimize_section(self, section_id, time_horizon=4):
        response = requests.post(
            f'{self.base_url}/optimize/schedule',
            headers=self.headers,
            params={
                'section_id': section_id,
                'time_horizon_hours': time_horizon
            }
        )
        return response.json()

# Usage
api = TrafficControlAPI('http://localhost:8000', 'your_token_here')
trains = api.get_trains(status='running')
optimization = api.optimize_section('section_1')
```

### JavaScript/Node.js Example

```javascript
class TrafficControlAPI {
    constructor(baseUrl, token) {
        this.baseUrl = baseUrl;
        this.headers = {
            'Authorization': `Bearer ${token}`,
            'Content-Type': 'application/json'
        };
    }
    
    async getTrains(filters = {}) {
        const params = new URLSearchParams(filters);
        const response = await fetch(`${this.baseUrl}/trains?${params}`, {
            headers: this.headers
        });
        return response.json();
    }
    
    async recordDecision(trainId, action, reason) {
        const response = await fetch(`${this.baseUrl}/decisions`, {
            method: 'POST',
            headers: this.headers,
            body: JSON.stringify({
                train_id: trainId,
                action: action,
                reason: reason
            })
        });
        return response.json();
    }
}

// Usage
const api = new TrafficControlAPI('http://localhost:8000', 'your_token_here');
const trains = await api.getTrains({ status: 'running' });
const decision = await api.recordDecision('TRN001', 'proceed', 'Clear path');
```

For more examples and detailed SDK documentation, visit the [GitHub repository](https://github.com/your-org/ai-train-traffic-control).