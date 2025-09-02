"""
Data models for the train traffic control system.
"""
from datetime import datetime, timedelta
from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
import uuid


class TrainType(str, Enum):
    EXPRESS = "express"
    LOCAL = "local"
    FREIGHT = "freight"
    SPECIAL = "special"
    MAINTENANCE = "maintenance"


class TrainStatus(str, Enum):
    SCHEDULED = "scheduled"
    RUNNING = "running"
    DELAYED = "delayed"
    HELD = "held"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class Priority(int, Enum):
    CRITICAL = 1  # Emergency, VIP trains
    HIGH = 2      # Express, Mail trains
    MEDIUM = 3    # Passenger trains
    LOW = 4       # Freight, goods trains
    LOWEST = 5    # Maintenance, empty stock


class SectionType(str, Enum):
    SINGLE_LINE = "single_line"
    DOUBLE_LINE = "double_line"
    MULTIPLE_LINE = "multiple_line"
    JUNCTION = "junction"


class SignalType(str, Enum):
    AUTOMATIC = "automatic"
    SEMI_AUTOMATIC = "semi_automatic"
    MANUAL = "manual"


class Station(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    code: str
    latitude: float
    longitude: float
    platforms: int
    can_cross: bool = True
    is_junction: bool = False
    
    class Config:
        use_enum_values = True


class Track(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    from_station: str
    to_station: str
    distance_km: float
    section_type: SectionType
    max_speed_kmh: int
    gradient: float = 0.0  # Percentage gradient
    signal_type: SignalType
    capacity_trains_per_hour: int
    
    class Config:
        use_enum_values = True


class Train(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    number: str
    name: str
    type: TrainType
    priority: Priority
    status: TrainStatus
    current_station: Optional[str] = None
    destination_station: str
    scheduled_arrival: datetime
    actual_arrival: Optional[datetime] = None
    scheduled_departure: datetime
    actual_departure: Optional[datetime] = None
    delay_minutes: int = 0
    speed_kmh: int = 80
    length_meters: int = 400
    weight_tons: int = 1000
    
    class Config:
        use_enum_values = True


class TrainRoute(BaseModel):
    train_id: str
    stations: List[str]  # Ordered list of station IDs
    scheduled_times: List[datetime]  # Arrival/departure times
    distances: List[float]  # Cumulative distances
    
    
class Conflict(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    train1_id: str
    train2_id: str
    location: str  # Station or track section
    conflict_type: str  # "crossing", "platform", "track_occupation"
    severity: str  # "critical", "high", "medium", "low"
    estimated_delay: int  # Minutes
    resolution_strategy: Optional[str] = None
    
    
class Decision(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = Field(default_factory=datetime.now)
    controller_id: str
    train_id: str
    action: str  # "proceed", "hold", "reroute", "priority_change"
    reason: str
    expected_impact: str
    confidence_score: float = Field(ge=0.0, le=1.0)
    is_ai_recommended: bool = True
    is_overridden: bool = False
    override_reason: Optional[str] = None


class SectionStatus(BaseModel):
    section_id: str
    current_trains: List[str]  # Train IDs currently in section
    capacity_utilization: float = Field(ge=0.0, le=1.0)
    average_speed: float
    conflicts: List[Conflict]
    last_updated: datetime = Field(default_factory=datetime.now)


class PerformanceMetrics(BaseModel):
    timestamp: datetime = Field(default_factory=datetime.now)
    section_id: str
    throughput_trains_per_hour: float
    average_delay_minutes: float
    on_time_performance: float = Field(ge=0.0, le=1.0)
    track_utilization: float = Field(ge=0.0, le=1.0)
    conflicts_resolved: int
    average_resolution_time: float


class OptimizationResult(BaseModel):
    timestamp: datetime = Field(default_factory=datetime.now)
    section_id: str
    optimized_schedule: Dict[str, Any]  # Train ID -> optimized timing
    expected_throughput: float
    expected_delays: Dict[str, int]  # Train ID -> delay minutes
    confidence_score: float = Field(ge=0.0, le=1.0)
    computation_time_ms: float
    constraints_satisfied: List[str]
    constraints_violated: List[str]


class WeatherCondition(BaseModel):
    timestamp: datetime = Field(default_factory=datetime.now)
    location: str
    condition: str  # "clear", "rain", "fog", "storm"
    visibility_km: float
    wind_speed_kmh: float
    temperature_c: float
    impact_factor: float = Field(ge=0.0, le=1.0)  # 0 = no impact, 1 = severe impact


class NetworkTopology(BaseModel):
    stations: List[Station]
    tracks: List[Track]
    adjacency_matrix: List[List[float]]  # Distance matrix
    
    
class BusinessRules(BaseModel):
    min_crossing_time_minutes: int = 5
    max_holding_time_minutes: int = 30
    priority_weights: Dict[Priority, float] = {
        Priority.CRITICAL: 1.0,
        Priority.HIGH: 0.8,
        Priority.MEDIUM: 0.6,
        Priority.LOW: 0.4,
        Priority.LOWEST: 0.2
    }
    safety_buffer_minutes: int = 2
    platform_occupation_time_minutes: int = 3
    
    class Config:
        use_enum_values = True