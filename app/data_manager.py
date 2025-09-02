"""
Data manager for handling all data operations.
"""
import asyncio
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
import json
import sqlite3
import aiosqlite
from contextlib import asynccontextmanager

from data.models import (
    Train, Track, Station, Decision, OptimizationResult,
    PerformanceMetrics, WeatherCondition, BusinessRules,
    TrainStatus, TrainType, Priority, SectionType
)


class DataManager:
    """
    Manages all data operations including database interactions and caching.
    """
    
    def __init__(self, db_path: str = "data/traffic_control.db"):
        self.db_path = db_path
        self.cache = {}
        self.cache_ttl = {}
        
    async def initialize(self):
        """Initialize database and create tables."""
        await self._create_tables()
        await self._populate_sample_data()
    
    async def close(self):
        """Close database connections and cleanup."""
        pass  # Add any cleanup if needed
    
    async def _create_tables(self):
        """Create database tables."""
        async with aiosqlite.connect(self.db_path) as db:
            # Trains table
            await db.execute("""
                CREATE TABLE IF NOT EXISTS trains (
                    id TEXT PRIMARY KEY,
                    number TEXT NOT NULL,
                    name TEXT NOT NULL,
                    type TEXT NOT NULL,
                    priority INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    current_station TEXT,
                    destination_station TEXT NOT NULL,
                    scheduled_arrival TEXT NOT NULL,
                    actual_arrival TEXT,
                    scheduled_departure TEXT NOT NULL,
                    actual_departure TEXT,
                    delay_minutes INTEGER DEFAULT 0,
                    speed_kmh INTEGER DEFAULT 80,
                    length_meters INTEGER DEFAULT 400,
                    weight_tons INTEGER DEFAULT 1000,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Stations table
            await db.execute("""
                CREATE TABLE IF NOT EXISTS stations (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    code TEXT UNIQUE NOT NULL,
                    latitude REAL NOT NULL,
                    longitude REAL NOT NULL,
                    platforms INTEGER DEFAULT 2,
                    can_cross BOOLEAN DEFAULT TRUE,
                    is_junction BOOLEAN DEFAULT FALSE,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Tracks table
            await db.execute("""
                CREATE TABLE IF NOT EXISTS tracks (
                    id TEXT PRIMARY KEY,
                    from_station TEXT NOT NULL,
                    to_station TEXT NOT NULL,
                    distance_km REAL NOT NULL,
                    section_type TEXT NOT NULL,
                    max_speed_kmh INTEGER DEFAULT 100,
                    gradient REAL DEFAULT 0.0,
                    signal_type TEXT DEFAULT 'automatic',
                    capacity_trains_per_hour INTEGER DEFAULT 12,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (from_station) REFERENCES stations (id),
                    FOREIGN KEY (to_station) REFERENCES stations (id)
                )
            """)
            
            # Decisions table
            await db.execute("""
                CREATE TABLE IF NOT EXISTS decisions (
                    id TEXT PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    controller_id TEXT NOT NULL,
                    train_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    expected_impact TEXT NOT NULL,
                    confidence_score REAL NOT NULL,
                    is_ai_recommended BOOLEAN DEFAULT TRUE,
                    is_overridden BOOLEAN DEFAULT FALSE,
                    override_reason TEXT,
                    FOREIGN KEY (train_id) REFERENCES trains (id)
                )
            """)
            
            # Performance metrics table
            await db.execute("""
                CREATE TABLE IF NOT EXISTS performance_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    section_id TEXT NOT NULL,
                    throughput_trains_per_hour REAL NOT NULL,
                    average_delay_minutes REAL NOT NULL,
                    on_time_performance REAL NOT NULL,
                    track_utilization REAL NOT NULL,
                    conflicts_resolved INTEGER DEFAULT 0,
                    average_resolution_time REAL DEFAULT 0.0
                )
            """)
            
            # Optimization results table
            await db.execute("""
                CREATE TABLE IF NOT EXISTS optimization_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    section_id TEXT NOT NULL,
                    optimized_schedule TEXT NOT NULL,  -- JSON
                    expected_throughput REAL NOT NULL,
                    expected_delays TEXT NOT NULL,  -- JSON
                    confidence_score REAL NOT NULL,
                    computation_time_ms REAL NOT NULL,
                    constraints_satisfied TEXT NOT NULL,  -- JSON
                    constraints_violated TEXT NOT NULL   -- JSON
                )
            """)
            
            # Weather conditions table
            await db.execute("""
                CREATE TABLE IF NOT EXISTS weather_conditions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    location TEXT NOT NULL,
                    condition TEXT NOT NULL,
                    visibility_km REAL NOT NULL,
                    wind_speed_kmh REAL NOT NULL,
                    temperature_c REAL NOT NULL,
                    impact_factor REAL NOT NULL
                )
            """)
            
            await db.commit()
    
    async def _populate_sample_data(self):
        """Populate database with sample data for demonstration."""
        # Check if data already exists
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("SELECT COUNT(*) FROM stations")
            count = await cursor.fetchone()
            if count[0] > 0:
                return  # Data already exists
        
        # Sample stations
        stations = [
            Station(id="STN001", name="Central Station", code="CS", latitude=28.6139, longitude=77.2090, platforms=8, is_junction=True),
            Station(id="STN002", name="North Junction", code="NJ", latitude=28.7041, longitude=77.1025, platforms=4, can_cross=True),
            Station(id="STN003", name="South Terminal", code="ST", latitude=28.5245, longitude=77.1855, platforms=6),
            Station(id="STN004", name="East Gate", code="EG", latitude=28.6508, longitude=77.2773, platforms=3),
            Station(id="STN005", name="West End", code="WE", latitude=28.5706, longitude=77.1379, platforms=2)
        ]
        
        # Sample tracks
        tracks = [
            Track(id="TRK001", from_station="STN001", to_station="STN002", distance_km=15.5, section_type=SectionType.DOUBLE_LINE, max_speed_kmh=120),
            Track(id="TRK002", from_station="STN002", to_station="STN003", distance_km=22.3, section_type=SectionType.SINGLE_LINE, max_speed_kmh=100),
            Track(id="TRK003", from_station="STN001", to_station="STN004", distance_km=18.7, section_type=SectionType.DOUBLE_LINE, max_speed_kmh=110),
            Track(id="TRK004", from_station="STN004", to_station="STN005", distance_km=12.1, section_type=SectionType.SINGLE_LINE, max_speed_kmh=80),
            Track(id="TRK005", from_station="STN003", to_station="STN005", distance_km=25.8, section_type=SectionType.DOUBLE_LINE, max_speed_kmh=100)
        ]
        
        # Sample trains
        base_time = datetime.now()
        trains = [
            Train(
                id="TRN001", number="12345", name="Rajdhani Express", 
                type=TrainType.EXPRESS, priority=Priority.HIGH, status=TrainStatus.RUNNING,
                current_station="STN001", destination_station="STN003",
                scheduled_arrival=base_time + timedelta(minutes=30),
                scheduled_departure=base_time + timedelta(minutes=35),
                delay_minutes=5, speed_kmh=120
            ),
            Train(
                id="TRN002", number="54321", name="Local Passenger", 
                type=TrainType.LOCAL, priority=Priority.MEDIUM, status=TrainStatus.SCHEDULED,
                current_station="STN002", destination_station="STN001",
                scheduled_arrival=base_time + timedelta(minutes=45),
                scheduled_departure=base_time + timedelta(minutes=47),
                delay_minutes=0, speed_kmh=80
            ),
            Train(
                id="TRN003", number="67890", name="Goods Special", 
                type=TrainType.FREIGHT, priority=Priority.LOW, status=TrainStatus.HELD,
                current_station="STN004", destination_station="STN005",
                scheduled_arrival=base_time + timedelta(hours=1),
                scheduled_departure=base_time + timedelta(hours=1, minutes=10),
                delay_minutes=15, speed_kmh=60, length_meters=800, weight_tons=2500
            ),
            Train(
                id="TRN004", number="11111", name="VIP Special", 
                type=TrainType.SPECIAL, priority=Priority.CRITICAL, status=TrainStatus.RUNNING,
                current_station="STN005", destination_station="STN001",
                scheduled_arrival=base_time + timedelta(minutes=20),
                scheduled_departure=base_time + timedelta(minutes=22),
                delay_minutes=0, speed_kmh=100
            )
        ]
        
        # Insert sample data
        await self._insert_stations(stations)
        await self._insert_tracks(tracks)
        await self._insert_trains(trains)
        
        # Sample weather condition
        weather = WeatherCondition(
            location="section_1",
            condition="clear",
            visibility_km=10.0,
            wind_speed_kmh=5.0,
            temperature_c=25.0,
            impact_factor=0.0
        )
        await self._insert_weather_condition(weather)
    
    # Train operations
    async def get_trains(self, status: Optional[TrainStatus] = None, 
                        train_type: Optional[TrainType] = None) -> List[Train]:
        """Get trains with optional filtering."""
        cache_key = f"trains_{status}_{train_type}"
        if self._is_cache_valid(cache_key):
            return self.cache[cache_key]
        
        query = "SELECT * FROM trains WHERE 1=1"
        params = []
        
        if status:
            query += " AND status = ?"
            params.append(status.value)
        
        if train_type:
            query += " AND type = ?"
            params.append(train_type.value)
        
        query += " ORDER BY scheduled_arrival"
        
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(query, params)
            rows = await cursor.fetchall()
            
            trains = []
            for row in rows:
                train_data = dict(zip([d[0] for d in cursor.description], row))
                train = self._row_to_train(train_data)
                trains.append(train)
            
            self._cache_set(cache_key, trains, ttl=30)  # 30 second cache
            return trains
    
    async def get_train(self, train_id: str) -> Optional[Train]:
        """Get a specific train by ID."""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("SELECT * FROM trains WHERE id = ?", (train_id,))
            row = await cursor.fetchone()
            
            if row:
                train_data = dict(zip([d[0] for d in cursor.description], row))
                return self._row_to_train(train_data)
            return None
    
    async def create_train(self, train: Train) -> Train:
        """Create a new train."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO trains (
                    id, number, name, type, priority, status, current_station,
                    destination_station, scheduled_arrival, actual_arrival,
                    scheduled_departure, actual_departure, delay_minutes,
                    speed_kmh, length_meters, weight_tons
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                train.id, train.number, train.name, train.type.value,
                train.priority.value, train.status.value, train.current_station,
                train.destination_station, train.scheduled_arrival.isoformat(),
                train.actual_arrival.isoformat() if train.actual_arrival else None,
                train.scheduled_departure.isoformat(),
                train.actual_departure.isoformat() if train.actual_departure else None,
                train.delay_minutes, train.speed_kmh, train.length_meters, train.weight_tons
            ))
            await db.commit()
        
        self._invalidate_cache("trains_")
        return train
    
    async def update_train(self, train_id: str, train: Train) -> Optional[Train]:
        """Update an existing train."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                UPDATE trains SET
                    number=?, name=?, type=?, priority=?, status=?, current_station=?,
                    destination_station=?, scheduled_arrival=?, actual_arrival=?,
                    scheduled_departure=?, actual_departure=?, delay_minutes=?,
                    speed_kmh=?, length_meters=?, weight_tons=?, updated_at=CURRENT_TIMESTAMP
                WHERE id=?
            """, (
                train.number, train.name, train.type.value, train.priority.value,
                train.status.value, train.current_station, train.destination_station,
                train.scheduled_arrival.isoformat(),
                train.actual_arrival.isoformat() if train.actual_arrival else None,
                train.scheduled_departure.isoformat(),
                train.actual_departure.isoformat() if train.actual_departure else None,
                train.delay_minutes, train.speed_kmh, train.length_meters, train.weight_tons,
                train_id
            ))
            await db.commit()
        
        self._invalidate_cache("trains_")
        return await self.get_train(train_id)
    
    # Section-specific operations
    async def get_trains_in_section(self, section_id: str) -> List[Train]:
        """Get all trains currently in a specific section."""
        # For demo purposes, return a subset of trains
        # In reality, this would use proper section-train relationships
        all_trains = await self.get_trains()
        return all_trains[:3]  # Return first 3 trains as demo
    
    async def get_tracks_in_section(self, section_id: str) -> List[Track]:
        """Get all tracks in a specific section."""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("SELECT * FROM tracks LIMIT 3")  # Demo: first 3 tracks
            rows = await cursor.fetchall()
            
            tracks = []
            for row in rows:
                track_data = dict(zip([d[0] for d in cursor.description], row))
                track = self._row_to_track(track_data)
                tracks.append(track)
            
            return tracks
    
    async def get_stations_in_section(self, section_id: str) -> List[Station]:
        """Get all stations in a specific section."""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("SELECT * FROM stations")
            rows = await cursor.fetchall()
            
            stations = []
            for row in rows:
                station_data = dict(zip([d[0] for d in cursor.description], row))
                station = self._row_to_station(station_data)
                stations.append(station)
            
            return stations
    
    # Decision operations
    async def store_decision(self, decision: Decision) -> Decision:
        """Store a traffic control decision."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO decisions (
                    id, timestamp, controller_id, train_id, action, reason,
                    expected_impact, confidence_score, is_ai_recommended,
                    is_overridden, override_reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                decision.id, decision.timestamp.isoformat(), decision.controller_id,
                decision.train_id, decision.action, decision.reason,
                decision.expected_impact, decision.confidence_score,
                decision.is_ai_recommended, decision.is_overridden, decision.override_reason
            ))
            await db.commit()
        
        return decision
    
    async def get_decisions(self, train_id: Optional[str] = None,
                           controller_id: Optional[str] = None,
                           limit: int = 100) -> List[Decision]:
        """Get decision history."""
        query = "SELECT * FROM decisions WHERE 1=1"
        params = []
        
        if train_id:
            query += " AND train_id = ?"
            params.append(train_id)
        
        if controller_id:
            query += " AND controller_id = ?"
            params.append(controller_id)
        
        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)
        
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(query, params)
            rows = await cursor.fetchall()
            
            decisions = []
            for row in rows:
                decision_data = dict(zip([d[0] for d in cursor.description], row))
                decision = self._row_to_decision(decision_data)
                decisions.append(decision)
            
            return decisions
    
    # Performance metrics operations
    async def store_performance_metrics(self, metrics: PerformanceMetrics) -> PerformanceMetrics:
        """Store performance metrics."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO performance_metrics (
                    timestamp, section_id, throughput_trains_per_hour,
                    average_delay_minutes, on_time_performance, track_utilization,
                    conflicts_resolved, average_resolution_time
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                metrics.timestamp.isoformat(), metrics.section_id,
                metrics.throughput_trains_per_hour, metrics.average_delay_minutes,
                metrics.on_time_performance, metrics.track_utilization,
                metrics.conflicts_resolved, metrics.average_resolution_time
            ))
            await db.commit()
        
        return metrics
    
    async def get_performance_metrics(self, section_id: str, hours: int = 24) -> List[PerformanceMetrics]:
        """Get performance metrics for a section."""
        since = datetime.now() - timedelta(hours=hours)
        
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("""
                SELECT * FROM performance_metrics 
                WHERE section_id = ? AND timestamp >= ?
                ORDER BY timestamp DESC
            """, (section_id, since.isoformat()))
            rows = await cursor.fetchall()
            
            metrics = []
            for row in rows:
                metrics_data = dict(zip([d[0] for d in cursor.description], row))
                metric = self._row_to_performance_metrics(metrics_data)
                metrics.append(metric)
            
            return metrics
    
    async def get_current_metrics(self, section_id: str) -> Optional[PerformanceMetrics]:
        """Get the most recent performance metrics for a section."""
        metrics_list = await self.get_performance_metrics(section_id, hours=1)
        return metrics_list[0] if metrics_list else None
    
    async def get_historical_metrics(self, section_id: str, hours: int = 168) -> List[PerformanceMetrics]:
        """Get historical performance metrics."""
        return await self.get_performance_metrics(section_id, hours)
    
    # Optimization results operations
    async def store_optimization_result(self, result: OptimizationResult) -> OptimizationResult:
        """Store optimization result."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO optimization_results (
                    timestamp, section_id, optimized_schedule, expected_throughput,
                    expected_delays, confidence_score, computation_time_ms,
                    constraints_satisfied, constraints_violated
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                result.timestamp.isoformat(), result.section_id,
                json.dumps(result.optimized_schedule), result.expected_throughput,
                json.dumps(result.expected_delays), result.confidence_score,
                result.computation_time_ms, json.dumps(result.constraints_satisfied),
                json.dumps(result.constraints_violated)
            ))
            await db.commit()
        
        return result
    
    # Weather operations
    async def get_current_weather(self, location: str) -> Optional[WeatherCondition]:
        """Get current weather conditions for a location."""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("""
                SELECT * FROM weather_conditions 
                WHERE location = ? 
                ORDER BY timestamp DESC 
                LIMIT 1
            """, (location,))
            row = await cursor.fetchone()
            
            if row:
                weather_data = dict(zip([d[0] for d in cursor.description], row))
                return self._row_to_weather_condition(weather_data)
            return None
    
    # Business rules operations
    async def get_business_rules(self) -> BusinessRules:
        """Get business rules configuration."""
        # For demo, return default rules
        # In production, this would be stored in database
        return BusinessRules()
    
    # Section operations
    async def get_active_sections(self) -> List[Dict[str, str]]:
        """Get list of active sections."""
        # For demo, return hardcoded sections
        return [
            {"id": "section_1", "name": "Central-North Section"},
            {"id": "section_2", "name": "North-South Section"},
            {"id": "section_3", "name": "East-West Section"}
        ]
    
    # Helper methods for data insertion
    async def _insert_stations(self, stations: List[Station]):
        """Insert stations into database."""
        async with aiosqlite.connect(self.db_path) as db:
            for station in stations:
                await db.execute("""
                    INSERT OR REPLACE INTO stations (
                        id, name, code, latitude, longitude, platforms, can_cross, is_junction
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    station.id, station.name, station.code, station.latitude,
                    station.longitude, station.platforms, station.can_cross, station.is_junction
                ))
            await db.commit()
    
    async def _insert_tracks(self, tracks: List[Track]):
        """Insert tracks into database."""
        async with aiosqlite.connect(self.db_path) as db:
            for track in tracks:
                await db.execute("""
                    INSERT OR REPLACE INTO tracks (
                        id, from_station, to_station, distance_km, section_type,
                        max_speed_kmh, gradient, signal_type, capacity_trains_per_hour
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    track.id, track.from_station, track.to_station, track.distance_km,
                    track.section_type.value, track.max_speed_kmh, track.gradient,
                    track.signal_type.value, track.capacity_trains_per_hour
                ))
            await db.commit()
    
    async def _insert_trains(self, trains: List[Train]):
        """Insert trains into database."""
        async with aiosqlite.connect(self.db_path) as db:
            for train in trains:
                await db.execute("""
                    INSERT OR REPLACE INTO trains (
                        id, number, name, type, priority, status, current_station,
                        destination_station, scheduled_arrival, actual_arrival,
                        scheduled_departure, actual_departure, delay_minutes,
                        speed_kmh, length_meters, weight_tons
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    train.id, train.number, train.name, train.type.value,
                    train.priority.value, train.status.value, train.current_station,
                    train.destination_station, train.scheduled_arrival.isoformat(),
                    train.actual_arrival.isoformat() if train.actual_arrival else None,
                    train.scheduled_departure.isoformat(),
                    train.actual_departure.isoformat() if train.actual_departure else None,
                    train.delay_minutes, train.speed_kmh, train.length_meters, train.weight_tons
                ))
            await db.commit()
    
    async def _insert_weather_condition(self, weather: WeatherCondition):
        """Insert weather condition into database."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO weather_conditions (
                    timestamp, location, condition, visibility_km,
                    wind_speed_kmh, temperature_c, impact_factor
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                weather.timestamp.isoformat(), weather.location, weather.condition,
                weather.visibility_km, weather.wind_speed_kmh, weather.temperature_c,
                weather.impact_factor
            ))
            await db.commit()
    
    # Helper methods for data conversion
    def _row_to_train(self, row: Dict) -> Train:
        """Convert database row to Train object."""
        return Train(
            id=row['id'],
            number=row['number'],
            name=row['name'],
            type=TrainType(row['type']),
            priority=Priority(row['priority']),
            status=TrainStatus(row['status']),
            current_station=row['current_station'],
            destination_station=row['destination_station'],
            scheduled_arrival=datetime.fromisoformat(row['scheduled_arrival']),
            actual_arrival=datetime.fromisoformat(row['actual_arrival']) if row['actual_arrival'] else None,
            scheduled_departure=datetime.fromisoformat(row['scheduled_departure']),
            actual_departure=datetime.fromisoformat(row['actual_departure']) if row['actual_departure'] else None,
            delay_minutes=row['delay_minutes'],
            speed_kmh=row['speed_kmh'],
            length_meters=row['length_meters'],
            weight_tons=row['weight_tons']
        )
    
    def _row_to_station(self, row: Dict) -> Station:
        """Convert database row to Station object."""
        return Station(
            id=row['id'],
            name=row['name'],
            code=row['code'],
            latitude=row['latitude'],
            longitude=row['longitude'],
            platforms=row['platforms'],
            can_cross=bool(row['can_cross']),
            is_junction=bool(row['is_junction'])
        )
    
    def _row_to_track(self, row: Dict) -> Track:
        """Convert database row to Track object."""
        return Track(
            id=row['id'],
            from_station=row['from_station'],
            to_station=row['to_station'],
            distance_km=row['distance_km'],
            section_type=SectionType(row['section_type']),
            max_speed_kmh=row['max_speed_kmh'],
            gradient=row['gradient'],
            signal_type=row['signal_type'],
            capacity_trains_per_hour=row['capacity_trains_per_hour']
        )
    
    def _row_to_decision(self, row: Dict) -> Decision:
        """Convert database row to Decision object."""
        return Decision(
            id=row['id'],
            timestamp=datetime.fromisoformat(row['timestamp']),
            controller_id=row['controller_id'],
            train_id=row['train_id'],
            action=row['action'],
            reason=row['reason'],
            expected_impact=row['expected_impact'],
            confidence_score=row['confidence_score'],
            is_ai_recommended=bool(row['is_ai_recommended']),
            is_overridden=bool(row['is_overridden']),
            override_reason=row['override_reason']
        )
    
    def _row_to_performance_metrics(self, row: Dict) -> PerformanceMetrics:
        """Convert database row to PerformanceMetrics object."""
        return PerformanceMetrics(
            timestamp=datetime.fromisoformat(row['timestamp']),
            section_id=row['section_id'],
            throughput_trains_per_hour=row['throughput_trains_per_hour'],
            average_delay_minutes=row['average_delay_minutes'],
            on_time_performance=row['on_time_performance'],
            track_utilization=row['track_utilization'],
            conflicts_resolved=row['conflicts_resolved'],
            average_resolution_time=row['average_resolution_time']
        )
    
    def _row_to_weather_condition(self, row: Dict) -> WeatherCondition:
        """Convert database row to WeatherCondition object."""
        return WeatherCondition(
            timestamp=datetime.fromisoformat(row['timestamp']),
            location=row['location'],
            condition=row['condition'],
            visibility_km=row['visibility_km'],
            wind_speed_kmh=row['wind_speed_kmh'],
            temperature_c=row['temperature_c'],
            impact_factor=row['impact_factor']
        )
    
    # Cache management
    def _is_cache_valid(self, key: str) -> bool:
        """Check if cache entry is valid."""
        return (key in self.cache and 
                key in self.cache_ttl and 
                datetime.now() < self.cache_ttl[key])
    
    def _cache_set(self, key: str, value: Any, ttl: int = 300):
        """Set cache entry with TTL."""
        self.cache[key] = value
        self.cache_ttl[key] = datetime.now() + timedelta(seconds=ttl)
    
    def _invalidate_cache(self, prefix: str):
        """Invalidate cache entries with given prefix."""
        keys_to_remove = [k for k in self.cache.keys() if k.startswith(prefix)]
        for key in keys_to_remove:
            del self.cache[key]
            if key in self.cache_ttl:
                del self.cache_ttl[key]