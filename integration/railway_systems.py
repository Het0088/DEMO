"""
Integration layer for external railway systems (TMS, Signaling, etc.).
"""
import asyncio
import aiohttp
import json
import logging
from typing import Dict, List, Any, Optional, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum
import ssl
import certifi

from data.models import Train, TrainStatus, WeatherCondition, Station, Track

logger = logging.getLogger(__name__)


class SystemType(str, Enum):
    TMS = "tms"  # Train Management System
    SIGNALING = "signaling"
    WEATHER = "weather"
    PASSENGER_INFO = "passenger_info"
    CCTV = "cctv"
    POWER = "power"
    MAINTENANCE = "maintenance"


@dataclass
class SystemConfig:
    """Configuration for external system integration."""
    system_type: SystemType
    base_url: str
    api_key: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None
    timeout: int = 30
    retry_attempts: int = 3
    retry_delay: int = 5
    use_ssl: bool = True
    custom_headers: Optional[Dict[str, str]] = None


class RailwaySystemIntegrator:
    """
    Main integration manager for all external railway systems.
    """
    
    def __init__(self):
        self.system_configs: Dict[SystemType, SystemConfig] = {}
        self.active_connections: Dict[SystemType, aiohttp.ClientSession] = {}
        self.data_callbacks: Dict[SystemType, List[Callable]] = {}
        self.last_sync_times: Dict[SystemType, datetime] = {}
        
    def register_system(self, config: SystemConfig):
        """Register an external system for integration."""
        self.system_configs[config.system_type] = config
        self.data_callbacks[config.system_type] = []
        logger.info(f"Registered {config.system_type} system: {config.base_url}")
    
    def add_data_callback(self, system_type: SystemType, callback: Callable):
        """Add a callback function for when data is received from a system."""
        if system_type in self.data_callbacks:
            self.data_callbacks[system_type].append(callback)
    
    async def initialize_connections(self):
        """Initialize connections to all registered systems."""
        for system_type, config in self.system_configs.items():
            try:
                session = await self._create_session(config)
                self.active_connections[system_type] = session
                
                # Test connection
                await self._test_connection(system_type)
                logger.info(f"Successfully connected to {system_type}")
                
            except Exception as e:
                logger.error(f"Failed to connect to {system_type}: {str(e)}")
    
    async def close_connections(self):
        """Close all system connections."""
        for system_type, session in self.active_connections.items():
            try:
                await session.close()
                logger.info(f"Closed connection to {system_type}")
            except Exception as e:
                logger.error(f"Error closing connection to {system_type}: {str(e)}")
        
        self.active_connections.clear()
    
    async def _create_session(self, config: SystemConfig) -> aiohttp.ClientSession:
        """Create HTTP session for a system."""
        headers = {"Content-Type": "application/json"}
        
        if config.custom_headers:
            headers.update(config.custom_headers)
        
        if config.api_key:
            headers["Authorization"] = f"Bearer {config.api_key}"
        
        # SSL context
        ssl_context = None
        if config.use_ssl:
            ssl_context = ssl.create_default_context(cafile=certifi.where())
        
        # Authentication
        auth = None
        if config.username and config.password:
            auth = aiohttp.BasicAuth(config.username, config.password)
        
        timeout = aiohttp.ClientTimeout(total=config.timeout)
        
        return aiohttp.ClientSession(
            headers=headers,
            auth=auth,
            timeout=timeout,
            connector=aiohttp.TCPConnector(ssl=ssl_context)
        )
    
    async def _test_connection(self, system_type: SystemType):
        """Test connection to a system."""
        config = self.system_configs[system_type]
        session = self.active_connections[system_type]
        
        # Define test endpoints for different systems
        test_endpoints = {
            SystemType.TMS: "/api/v1/health",
            SystemType.SIGNALING: "/status",
            SystemType.WEATHER: "/current",
            SystemType.PASSENGER_INFO: "/health",
            SystemType.CCTV: "/status",
            SystemType.POWER: "/health",
            SystemType.MAINTENANCE: "/status"
        }
        
        test_endpoint = test_endpoints.get(system_type, "/health")
        url = f"{config.base_url}{test_endpoint}"
        
        async with session.get(url) as response:
            if response.status != 200:
                raise Exception(f"Health check failed with status {response.status}")
    
    async def sync_train_data(self) -> List[Train]:
        """Sync train data from TMS."""
        if SystemType.TMS not in self.active_connections:
            logger.warning("TMS not connected")
            return []
        
        try:
            config = self.system_configs[SystemType.TMS]
            session = self.active_connections[SystemType.TMS]
            
            url = f"{config.base_url}/api/v1/trains/active"
            
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    trains = self._parse_tms_train_data(data)
                    
                    # Update sync time
                    self.last_sync_times[SystemType.TMS] = datetime.now()
                    
                    # Call callbacks
                    for callback in self.data_callbacks[SystemType.TMS]:
                        try:
                            await callback(trains)
                        except Exception as e:
                            logger.error(f"Callback error: {str(e)}")
                    
                    return trains
                else:
                    logger.error(f"Failed to sync train data: HTTP {response.status}")
                    return []
                    
        except Exception as e:
            logger.error(f"Error syncing train data: {str(e)}")
            return []
    
    async def get_signal_status(self, section_id: str) -> Dict[str, Any]:
        """Get signal status for a section."""
        if SystemType.SIGNALING not in self.active_connections:
            logger.warning("Signaling system not connected")
            return {}
        
        try:
            config = self.system_configs[SystemType.SIGNALING]
            session = self.active_connections[SystemType.SIGNALING]
            
            url = f"{config.base_url}/api/signals/section/{section_id}"
            
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    return self._parse_signal_data(data)
                else:
                    logger.error(f"Failed to get signal status: HTTP {response.status}")
                    return {}
                    
        except Exception as e:
            logger.error(f"Error getting signal status: {str(e)}")
            return {}
    
    async def get_weather_conditions(self, location: str) -> Optional[WeatherCondition]:
        """Get weather conditions for a location."""
        if SystemType.WEATHER not in self.active_connections:
            logger.warning("Weather system not connected")
            return None
        
        try:
            config = self.system_configs[SystemType.WEATHER]
            session = self.active_connections[SystemType.WEATHER]
            
            url = f"{config.base_url}/api/weather/current"
            params = {"location": location}
            
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    return self._parse_weather_data(data, location)
                else:
                    logger.error(f"Failed to get weather data: HTTP {response.status}")
                    return None
                    
        except Exception as e:
            logger.error(f"Error getting weather data: {str(e)}")
            return None
    
    async def send_train_command(self, train_id: str, command: str, 
                                parameters: Optional[Dict[str, Any]] = None) -> bool:
        """Send command to TMS for a specific train."""
        if SystemType.TMS not in self.active_connections:
            logger.warning("TMS not connected")
            return False
        
        try:
            config = self.system_configs[SystemType.TMS]
            session = self.active_connections[SystemType.TMS]
            
            url = f"{config.base_url}/api/v1/trains/{train_id}/command"
            
            payload = {
                "command": command,
                "parameters": parameters or {},
                "timestamp": datetime.now().isoformat(),
                "source": "traffic_control_ai"
            }
            
            async with session.post(url, json=payload) as response:
                if response.status == 200:
                    logger.info(f"Command '{command}' sent to train {train_id}")
                    return True
                else:
                    logger.error(f"Failed to send command: HTTP {response.status}")
                    return False
                    
        except Exception as e:
            logger.error(f"Error sending train command: {str(e)}")
            return False
    
    async def update_passenger_information(self, station_id: str, 
                                          announcements: List[Dict[str, Any]]) -> bool:
        """Update passenger information displays."""
        if SystemType.PASSENGER_INFO not in self.active_connections:
            logger.warning("Passenger info system not connected")
            return False
        
        try:
            config = self.system_configs[SystemType.PASSENGER_INFO]
            session = self.active_connections[SystemType.PASSENGER_INFO]
            
            url = f"{config.base_url}/api/stations/{station_id}/announcements"
            
            payload = {
                "station_id": station_id,
                "announcements": announcements,
                "timestamp": datetime.now().isoformat()
            }
            
            async with session.post(url, json=payload) as response:
                if response.status == 200:
                    logger.info(f"Updated passenger info for station {station_id}")
                    return True
                else:
                    logger.error(f"Failed to update passenger info: HTTP {response.status}")
                    return False
                    
        except Exception as e:
            logger.error(f"Error updating passenger info: {str(e)}")
            return False
    
    async def get_maintenance_schedules(self) -> List[Dict[str, Any]]:
        """Get maintenance schedules that might affect operations."""
        if SystemType.MAINTENANCE not in self.active_connections:
            logger.warning("Maintenance system not connected")
            return []
        
        try:
            config = self.system_configs[SystemType.MAINTENANCE]
            session = self.active_connections[SystemType.MAINTENANCE]
            
            url = f"{config.base_url}/api/schedules/active"
            
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    return self._parse_maintenance_data(data)
                else:
                    logger.error(f"Failed to get maintenance schedules: HTTP {response.status}")
                    return []
                    
        except Exception as e:
            logger.error(f"Error getting maintenance schedules: {str(e)}")
            return []
    
    async def start_real_time_monitoring(self):
        """Start real-time monitoring of all connected systems."""
        monitoring_tasks = []
        
        for system_type in self.active_connections.keys():
            task = asyncio.create_task(self._monitor_system(system_type))
            monitoring_tasks.append(task)
        
        logger.info(f"Started real-time monitoring for {len(monitoring_tasks)} systems")
        
        # Wait for all monitoring tasks
        try:
            await asyncio.gather(*monitoring_tasks)
        except Exception as e:
            logger.error(f"Error in real-time monitoring: {str(e)}")
    
    async def _monitor_system(self, system_type: SystemType):
        """Monitor a specific system for real-time updates."""
        config = self.system_configs[system_type]
        
        # Define monitoring intervals for different systems
        intervals = {
            SystemType.TMS: 30,  # 30 seconds
            SystemType.SIGNALING: 15,  # 15 seconds
            SystemType.WEATHER: 300,  # 5 minutes
            SystemType.PASSENGER_INFO: 60,  # 1 minute
            SystemType.CCTV: 60,  # 1 minute
            SystemType.POWER: 120,  # 2 minutes
            SystemType.MAINTENANCE: 3600  # 1 hour
        }
        
        interval = intervals.get(system_type, 60)
        
        while True:
            try:
                if system_type == SystemType.TMS:
                    await self.sync_train_data()
                elif system_type == SystemType.WEATHER:
                    # Monitor weather for all sections
                    for section in ["section_1", "section_2", "section_3"]:
                        await self.get_weather_conditions(section)
                elif system_type == SystemType.SIGNALING:
                    # Monitor signals for all sections
                    for section in ["section_1", "section_2", "section_3"]:
                        await self.get_signal_status(section)
                
                await asyncio.sleep(interval)
                
            except Exception as e:
                logger.error(f"Error monitoring {system_type}: {str(e)}")
                await asyncio.sleep(interval)
    
    # Data parsing methods
    def _parse_tms_train_data(self, data: Dict[str, Any]) -> List[Train]:
        """Parse train data from TMS format."""
        trains = []
        
        for train_data in data.get("trains", []):
            try:
                train = Train(
                    id=train_data.get("id"),
                    number=train_data.get("number"),
                    name=train_data.get("name"),
                    type=train_data.get("type", "local"),
                    priority=train_data.get("priority", 3),
                    status=train_data.get("status", "scheduled"),
                    current_station=train_data.get("current_location"),
                    destination_station=train_data.get("destination"),
                    scheduled_arrival=datetime.fromisoformat(train_data.get("scheduled_arrival")),
                    scheduled_departure=datetime.fromisoformat(train_data.get("scheduled_departure")),
                    actual_arrival=datetime.fromisoformat(train_data["actual_arrival"]) if train_data.get("actual_arrival") else None,
                    actual_departure=datetime.fromisoformat(train_data["actual_departure"]) if train_data.get("actual_departure") else None,
                    delay_minutes=train_data.get("delay_minutes", 0),
                    speed_kmh=train_data.get("current_speed", 80),
                    length_meters=train_data.get("length", 400),
                    weight_tons=train_data.get("weight", 1000)
                )
                trains.append(train)
                
            except Exception as e:
                logger.error(f"Error parsing train data: {str(e)}")
                continue
        
        return trains
    
    def _parse_signal_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Parse signal data from signaling system format."""
        return {
            "signals": data.get("signals", []),
            "blocks": data.get("track_blocks", []),
            "interlocking_status": data.get("interlocking", "normal"),
            "last_updated": data.get("timestamp", datetime.now().isoformat())
        }
    
    def _parse_weather_data(self, data: Dict[str, Any], location: str) -> WeatherCondition:
        """Parse weather data from weather system format."""
        # Map weather conditions to impact factors
        condition_impacts = {
            "clear": 0.0,
            "cloudy": 0.1,
            "light_rain": 0.2,
            "rain": 0.3,
            "heavy_rain": 0.5,
            "fog": 0.4,
            "dense_fog": 0.7,
            "storm": 0.8,
            "snow": 0.6,
            "heavy_snow": 0.9
        }
        
        condition = data.get("condition", "clear").lower().replace(" ", "_")
        impact_factor = condition_impacts.get(condition, 0.0)
        
        return WeatherCondition(
            location=location,
            condition=condition,
            visibility_km=data.get("visibility_km", 10.0),
            wind_speed_kmh=data.get("wind_speed", 0.0),
            temperature_c=data.get("temperature", 25.0),
            impact_factor=impact_factor
        )
    
    def _parse_maintenance_data(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse maintenance schedule data."""
        schedules = []
        
        for schedule in data.get("schedules", []):
            schedules.append({
                "id": schedule.get("id"),
                "type": schedule.get("maintenance_type"),
                "location": schedule.get("location"),
                "start_time": schedule.get("start_time"),
                "end_time": schedule.get("end_time"),
                "impact_level": schedule.get("impact_level", "medium"),
                "affected_tracks": schedule.get("affected_tracks", []),
                "description": schedule.get("description", "")
            })
        
        return schedules
    
    def get_system_status(self) -> Dict[SystemType, Dict[str, Any]]:
        """Get status of all integrated systems."""
        status = {}
        
        for system_type, config in self.system_configs.items():
            is_connected = system_type in self.active_connections
            last_sync = self.last_sync_times.get(system_type)
            
            status[system_type] = {
                "connected": is_connected,
                "base_url": config.base_url,
                "last_sync": last_sync.isoformat() if last_sync else None,
                "sync_age_minutes": (datetime.now() - last_sync).total_seconds() / 60 if last_sync else None
            }
        
        return status


class MockRailwaySystem:
    """
    Mock railway system for testing and demonstration.
    """
    
    def __init__(self, system_type: SystemType):
        self.system_type = system_type
        self.mock_data = self._generate_mock_data()
    
    def _generate_mock_data(self) -> Dict[str, Any]:
        """Generate mock data based on system type."""
        if self.system_type == SystemType.TMS:
            return {
                "trains": [
                    {
                        "id": "TRN001",
                        "number": "12345",
                        "name": "Rajdhani Express",
                        "type": "express",
                        "priority": 2,
                        "status": "running",
                        "current_location": "STN001",
                        "destination": "STN003",
                        "scheduled_arrival": (datetime.now() + timedelta(minutes=30)).isoformat(),
                        "scheduled_departure": (datetime.now() + timedelta(minutes=35)).isoformat(),
                        "delay_minutes": 5,
                        "current_speed": 120,
                        "length": 400,
                        "weight": 1000
                    }
                ]
            }
        
        elif self.system_type == SystemType.WEATHER:
            return {
                "condition": "clear",
                "visibility_km": 10.0,
                "wind_speed": 5.0,
                "temperature": 25.0
            }
        
        elif self.system_type == SystemType.SIGNALING:
            return {
                "signals": [
                    {"id": "SIG001", "aspect": "green", "location": "STN001_OUT"},
                    {"id": "SIG002", "aspect": "yellow", "location": "STN002_IN"}
                ],
                "track_blocks": [
                    {"id": "BLK001", "occupied": False, "train_id": None},
                    {"id": "BLK002", "occupied": True, "train_id": "TRN001"}
                ],
                "interlocking": "normal"
            }
        
        return {}
    
    async def get_data(self, endpoint: str) -> Dict[str, Any]:
        """Get mock data for an endpoint."""
        # Add some randomness to make it more realistic
        import random
        
        data = self.mock_data.copy()
        
        if self.system_type == SystemType.TMS:
            # Randomize delays
            for train in data.get("trains", []):
                train["delay_minutes"] = random.randint(0, 20)
                train["current_speed"] = random.randint(60, 120)
        
        elif self.system_type == SystemType.WEATHER:
            conditions = ["clear", "cloudy", "light_rain", "rain", "fog"]
            data["condition"] = random.choice(conditions)
            data["visibility_km"] = random.uniform(1.0, 15.0)
            data["wind_speed"] = random.uniform(0.0, 25.0)
            data["temperature"] = random.uniform(10.0, 35.0)
        
        return data


# Integration factory
class IntegrationFactory:
    """Factory for creating system integrations."""
    
    @staticmethod
    def create_integrator() -> RailwaySystemIntegrator:
        """Create a configured railway system integrator."""
        integrator = RailwaySystemIntegrator()
        
        # Register mock systems for demonstration
        # In production, these would be real system configurations
        
        # TMS Integration
        tms_config = SystemConfig(
            system_type=SystemType.TMS,
            base_url="http://tms.railway.gov.in",
            api_key="tms_api_key_here",
            timeout=30
        )
        integrator.register_system(tms_config)
        
        # Signaling System Integration
        signaling_config = SystemConfig(
            system_type=SystemType.SIGNALING,
            base_url="http://signaling.railway.gov.in",
            username="signal_user",
            password="signal_pass",
            timeout=15
        )
        integrator.register_system(signaling_config)
        
        # Weather System Integration
        weather_config = SystemConfig(
            system_type=SystemType.WEATHER,
            base_url="http://weather.railway.gov.in",
            api_key="weather_api_key",
            timeout=10
        )
        integrator.register_system(weather_config)
        
        # Passenger Information System
        pis_config = SystemConfig(
            system_type=SystemType.PASSENGER_INFO,
            base_url="http://pis.railway.gov.in",
            api_key="pis_api_key",
            timeout=20
        )
        integrator.register_system(pis_config)
        
        return integrator


# Usage example
async def main():
    """Example usage of the railway system integrator."""
    integrator = IntegrationFactory.create_integrator()
    
    try:
        # Initialize connections
        await integrator.initialize_connections()
        
        # Sync train data
        trains = await integrator.sync_train_data()
        print(f"Synced {len(trains)} trains")
        
        # Get weather conditions
        weather = await integrator.get_weather_conditions("section_1")
        if weather:
            print(f"Weather: {weather.condition}, Impact: {weather.impact_factor}")
        
        # Get signal status
        signals = await integrator.get_signal_status("section_1")
        print(f"Signal status: {signals}")
        
        # Send train command
        success = await integrator.send_train_command("TRN001", "reduce_speed", {"target_speed": 60})
        print(f"Command sent: {success}")
        
    finally:
        await integrator.close_connections()


if __name__ == "__main__":
    asyncio.run(main())