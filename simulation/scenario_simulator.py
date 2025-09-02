"""
Scenario simulator for what-if analysis in train traffic control.
"""
import asyncio
import copy
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
import numpy as np
import json

from data.models import (
    Train, Track, Station, TrainStatus, TrainType, Priority,
    PerformanceMetrics, WeatherCondition, OptimizationResult
)
from models.optimization_engine import TrainSchedulingOptimizer, ConflictResolver
from models.ml_models import ModelManager


class ScenarioSimulator:
    """
    Simulates different operational scenarios for what-if analysis.
    """
    
    def __init__(self):
        self.model_manager = ModelManager()
        self.scenario_cache = {}
    
    async def run_scenario(self, scenario_config: Dict[str, Any]) -> Dict[str, Any]:
        """Run a complete scenario simulation."""
        scenario_id = scenario_config.get("id", f"scenario_{datetime.now().timestamp()}")
        scenario_type = scenario_config.get("type", "standard")
        
        try:
            # Parse scenario configuration
            simulation_params = self._parse_scenario_config(scenario_config)
            
            # Run simulation based on type
            if scenario_type == "delay_impact":
                result = await self._simulate_delay_impact(simulation_params)
            elif scenario_type == "route_change":
                result = await self._simulate_route_change(simulation_params)
            elif scenario_type == "capacity_test":
                result = await self._simulate_capacity_test(simulation_params)
            elif scenario_type == "weather_impact":
                result = await self._simulate_weather_impact(simulation_params)
            elif scenario_type == "priority_change":
                result = await self._simulate_priority_change(simulation_params)
            else:
                result = await self._simulate_standard_scenario(simulation_params)
            
            # Cache result for future reference
            self.scenario_cache[scenario_id] = result
            
            return {
                "scenario_id": scenario_id,
                "scenario_type": scenario_type,
                "simulation_result": result,
                "timestamp": datetime.now().isoformat(),
                "success": True
            }
            
        except Exception as e:
            return {
                "scenario_id": scenario_id,
                "scenario_type": scenario_type,
                "error": str(e),
                "timestamp": datetime.now().isoformat(),
                "success": False
            }
    
    def _parse_scenario_config(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Parse and validate scenario configuration."""
        return {
            "trains": config.get("trains", []),
            "tracks": config.get("tracks", []),
            "stations": config.get("stations", []),
            "time_horizon_hours": config.get("time_horizon_hours", 4),
            "weather_conditions": config.get("weather_conditions"),
            "disruptions": config.get("disruptions", []),
            "parameters": config.get("parameters", {})
        }
    
    async def _simulate_delay_impact(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Simulate the impact of train delays on overall system performance."""
        trains = self._create_train_objects(params["trains"])
        tracks = self._create_track_objects(params["tracks"])
        stations = self._create_station_objects(params["stations"])
        
        # Baseline scenario (no additional delays)
        baseline_result = await self._run_optimization_simulation(
            trains, tracks, stations, params["time_horizon_hours"]
        )
        
        # Apply delays from disruptions
        delayed_trains = copy.deepcopy(trains)
        for disruption in params["disruptions"]:
            if disruption["type"] == "delay":
                train_id = disruption["train_id"]
                delay_minutes = disruption["delay_minutes"]
                
                for train in delayed_trains:
                    if train.id == train_id:
                        train.delay_minutes += delay_minutes
                        train.scheduled_arrival += timedelta(minutes=delay_minutes)
                        train.scheduled_departure += timedelta(minutes=delay_minutes)
        
        # Delayed scenario
        delayed_result = await self._run_optimization_simulation(
            delayed_trains, tracks, stations, params["time_horizon_hours"]
        )
        
        # Calculate impact metrics
        impact_analysis = self._calculate_delay_impact(baseline_result, delayed_result)
        
        return {
            "baseline_scenario": baseline_result,
            "delayed_scenario": delayed_result,
            "impact_analysis": impact_analysis,
            "recommendations": self._generate_delay_recommendations(impact_analysis)
        }
    
    async def _simulate_route_change(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Simulate the impact of route changes."""
        trains = self._create_train_objects(params["trains"])
        tracks = self._create_track_objects(params["tracks"])
        stations = self._create_station_objects(params["stations"])
        
        # Original route scenario
        original_result = await self._run_optimization_simulation(
            trains, tracks, stations, params["time_horizon_hours"]
        )
        
        # Apply route changes
        rerouted_trains = copy.deepcopy(trains)
        for disruption in params["disruptions"]:
            if disruption["type"] == "reroute":
                train_id = disruption["train_id"]
                new_route = disruption["new_route"]
                additional_distance = disruption.get("additional_distance", 0)
                additional_time = disruption.get("additional_time", 0)
                
                for train in rerouted_trains:
                    if train.id == train_id:
                        # Update destination if specified
                        if "destination_station" in disruption:
                            train.destination_station = disruption["destination_station"]
                        
                        # Add additional time due to rerouting
                        train.scheduled_arrival += timedelta(minutes=additional_time)
                        train.scheduled_departure += timedelta(minutes=additional_time)
        
        # Rerouted scenario
        rerouted_result = await self._run_optimization_simulation(
            rerouted_trains, tracks, stations, params["time_horizon_hours"]
        )
        
        # Calculate route impact
        route_impact = self._calculate_route_impact(original_result, rerouted_result)
        
        return {
            "original_scenario": original_result,
            "rerouted_scenario": rerouted_result,
            "route_impact": route_impact,
            "recommendations": self._generate_route_recommendations(route_impact)
        }
    
    async def _simulate_capacity_test(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Simulate system performance under different capacity loads."""
        base_trains = self._create_train_objects(params["trains"])
        tracks = self._create_track_objects(params["tracks"])
        stations = self._create_station_objects(params["stations"])
        
        capacity_scenarios = {}
        load_factors = [0.5, 0.75, 1.0, 1.25, 1.5]  # 50% to 150% of current load
        
        for load_factor in load_factors:
            # Scale number of trains
            num_trains = max(1, int(len(base_trains) * load_factor))
            test_trains = base_trains[:num_trains]
            
            # If we need more trains, duplicate existing ones with time offsets
            if num_trains > len(base_trains):
                additional_trains = num_trains - len(base_trains)
                for i in range(additional_trains):
                    base_train = base_trains[i % len(base_trains)]
                    new_train = copy.deepcopy(base_train)
                    new_train.id = f"{base_train.id}_dup_{i}"
                    new_train.number = f"{base_train.number}_D{i}"
                    
                    # Offset timing
                    offset_minutes = (i + 1) * 15  # 15-minute intervals
                    new_train.scheduled_arrival += timedelta(minutes=offset_minutes)
                    new_train.scheduled_departure += timedelta(minutes=offset_minutes)
                    
                    test_trains.append(new_train)
            
            # Run simulation for this capacity
            scenario_result = await self._run_optimization_simulation(
                test_trains, tracks, stations, params["time_horizon_hours"]
            )
            
            capacity_scenarios[f"load_{load_factor}"] = {
                "load_factor": load_factor,
                "train_count": len(test_trains),
                "result": scenario_result
            }
        
        # Analyze capacity limits
        capacity_analysis = self._analyze_capacity_limits(capacity_scenarios)
        
        return {
            "capacity_scenarios": capacity_scenarios,
            "capacity_analysis": capacity_analysis,
            "recommendations": self._generate_capacity_recommendations(capacity_analysis)
        }
    
    async def _simulate_weather_impact(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Simulate the impact of different weather conditions."""
        trains = self._create_train_objects(params["trains"])
        tracks = self._create_track_objects(params["tracks"])
        stations = self._create_station_objects(params["stations"])
        
        weather_scenarios = {}
        weather_conditions = [
            {"condition": "clear", "impact_factor": 0.0, "speed_reduction": 0},
            {"condition": "rain", "impact_factor": 0.3, "speed_reduction": 10},
            {"condition": "fog", "impact_factor": 0.5, "speed_reduction": 20},
            {"condition": "storm", "impact_factor": 0.8, "speed_reduction": 40}
        ]
        
        for weather in weather_conditions:
            # Apply weather impact to trains
            weather_trains = copy.deepcopy(trains)
            for train in weather_trains:
                # Reduce speed due to weather
                train.speed_kmh = max(20, train.speed_kmh - weather["speed_reduction"])
                
                # Add weather-related delays
                weather_delay = int(weather["impact_factor"] * 15)  # Up to 15 minutes
                train.delay_minutes += weather_delay
                if weather_delay > 0:
                    train.scheduled_arrival += timedelta(minutes=weather_delay)
                    train.scheduled_departure += timedelta(minutes=weather_delay)
            
            # Run simulation
            scenario_result = await self._run_optimization_simulation(
                weather_trains, tracks, stations, params["time_horizon_hours"]
            )
            
            weather_scenarios[weather["condition"]] = {
                "weather_condition": weather,
                "result": scenario_result
            }
        
        # Analyze weather impact
        weather_analysis = self._analyze_weather_impact(weather_scenarios)
        
        return {
            "weather_scenarios": weather_scenarios,
            "weather_analysis": weather_analysis,
            "recommendations": self._generate_weather_recommendations(weather_analysis)
        }
    
    async def _simulate_priority_change(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Simulate the impact of changing train priorities."""
        trains = self._create_train_objects(params["trains"])
        tracks = self._create_track_objects(params["tracks"])
        stations = self._create_station_objects(params["stations"])
        
        # Original priority scenario
        original_result = await self._run_optimization_simulation(
            trains, tracks, stations, params["time_horizon_hours"]
        )
        
        # Modified priority scenario
        priority_trains = copy.deepcopy(trains)
        for disruption in params["disruptions"]:
            if disruption["type"] == "priority_change":
                train_id = disruption["train_id"]
                new_priority = Priority(disruption["new_priority"])
                
                for train in priority_trains:
                    if train.id == train_id:
                        train.priority = new_priority
        
        priority_result = await self._run_optimization_simulation(
            priority_trains, tracks, stations, params["time_horizon_hours"]
        )
        
        # Calculate priority impact
        priority_impact = self._calculate_priority_impact(original_result, priority_result)
        
        return {
            "original_scenario": original_result,
            "priority_changed_scenario": priority_result,
            "priority_impact": priority_impact,
            "recommendations": self._generate_priority_recommendations(priority_impact)
        }
    
    async def _simulate_standard_scenario(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Run a standard simulation scenario."""
        trains = self._create_train_objects(params["trains"])
        tracks = self._create_track_objects(params["tracks"])
        stations = self._create_station_objects(params["stations"])
        
        result = await self._run_optimization_simulation(
            trains, tracks, stations, params["time_horizon_hours"]
        )
        
        return {
            "scenario_result": result,
            "performance_metrics": self._calculate_performance_metrics(result),
            "recommendations": self._generate_standard_recommendations(result)
        }
    
    async def _run_optimization_simulation(self, trains: List[Train], tracks: List[Track],
                                         stations: List[Station], time_horizon: int) -> Dict[str, Any]:
        """Run the optimization simulation for given parameters."""
        from data.models import BusinessRules
        
        # Create optimizer
        business_rules = BusinessRules()
        optimizer = TrainSchedulingOptimizer(business_rules)
        
        # Run optimization
        optimization_result = optimizer.optimize_section_schedule(
            trains, tracks, stations, time_horizon
        )
        
        # Calculate additional metrics
        conflict_resolver = ConflictResolver(business_rules)
        conflicts = conflict_resolver.detect_conflicts(trains, tracks)
        
        # Simulate train movements based on optimization result
        simulation_events = self._simulate_train_movements(
            trains, optimization_result.optimized_schedule
        )
        
        return {
            "optimization_result": optimization_result.dict(),
            "conflicts": [c.dict() for c in conflicts],
            "simulation_events": simulation_events,
            "performance_summary": {
                "total_trains": len(trains),
                "completed_trains": len([t for t in trains if t.status != TrainStatus.CANCELLED]),
                "total_delays": sum(optimization_result.expected_delays.values()),
                "average_delay": np.mean(list(optimization_result.expected_delays.values())) if optimization_result.expected_delays else 0,
                "throughput": optimization_result.expected_throughput,
                "conflicts_count": len(conflicts)
            }
        }
    
    def _simulate_train_movements(self, trains: List[Train], 
                                 optimized_schedule: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Simulate individual train movements based on optimized schedule."""
        events = []
        
        for train in trains:
            if train.id in optimized_schedule:
                schedule = optimized_schedule[train.id]
                
                # Departure event
                events.append({
                    "train_id": train.id,
                    "train_number": train.number,
                    "event_type": "departure",
                    "station": train.current_station,
                    "scheduled_time": schedule.get("departure", 0),
                    "delay": schedule.get("delay", 0)
                })
                
                # Arrival event
                events.append({
                    "train_id": train.id,
                    "train_number": train.number,
                    "event_type": "arrival",
                    "station": train.destination_station,
                    "scheduled_time": schedule.get("arrival", 0),
                    "delay": schedule.get("delay", 0)
                })
        
        # Sort events by time
        events.sort(key=lambda x: x["scheduled_time"])
        
        return events
    
    # Helper methods for creating objects from dictionaries
    def _create_train_objects(self, train_data: List[Dict]) -> List[Train]:
        """Create Train objects from dictionary data."""
        trains = []
        for data in train_data:
            train = Train(
                id=data.get("id", f"train_{len(trains)}"),
                number=data.get("number", f"T{len(trains):03d}"),
                name=data.get("name", f"Train {len(trains)}"),
                type=TrainType(data.get("type", "local")),
                priority=Priority(data.get("priority", 3)),
                status=TrainStatus(data.get("status", "scheduled")),
                current_station=data.get("current_station"),
                destination_station=data.get("destination_station", "STN001"),
                scheduled_arrival=datetime.fromisoformat(data.get("scheduled_arrival", datetime.now().isoformat())),
                scheduled_departure=datetime.fromisoformat(data.get("scheduled_departure", datetime.now().isoformat())),
                delay_minutes=data.get("delay_minutes", 0),
                speed_kmh=data.get("speed_kmh", 80),
                length_meters=data.get("length_meters", 400),
                weight_tons=data.get("weight_tons", 1000)
            )
            trains.append(train)
        return trains
    
    def _create_track_objects(self, track_data: List[Dict]) -> List[Track]:
        """Create Track objects from dictionary data."""
        tracks = []
        for data in track_data:
            track = Track(
                id=data.get("id", f"track_{len(tracks)}"),
                from_station=data.get("from_station", "STN001"),
                to_station=data.get("to_station", "STN002"),
                distance_km=data.get("distance_km", 10.0),
                section_type=data.get("section_type", "double_line"),
                max_speed_kmh=data.get("max_speed_kmh", 100),
                capacity_trains_per_hour=data.get("capacity_trains_per_hour", 12)
            )
            tracks.append(track)
        return tracks
    
    def _create_station_objects(self, station_data: List[Dict]) -> List[Station]:
        """Create Station objects from dictionary data."""
        stations = []
        for data in station_data:
            station = Station(
                id=data.get("id", f"station_{len(stations)}"),
                name=data.get("name", f"Station {len(stations)}"),
                code=data.get("code", f"S{len(stations):02d}"),
                latitude=data.get("latitude", 0.0),
                longitude=data.get("longitude", 0.0),
                platforms=data.get("platforms", 2),
                can_cross=data.get("can_cross", True)
            )
            stations.append(station)
        return stations
    
    # Impact analysis methods
    def _calculate_delay_impact(self, baseline: Dict, delayed: Dict) -> Dict[str, Any]:
        """Calculate the impact of delays on system performance."""
        baseline_perf = baseline["performance_summary"]
        delayed_perf = delayed["performance_summary"]
        
        return {
            "throughput_change": delayed_perf["throughput"] - baseline_perf["throughput"],
            "average_delay_change": delayed_perf["average_delay"] - baseline_perf["average_delay"],
            "total_delay_change": delayed_perf["total_delays"] - baseline_perf["total_delays"],
            "conflicts_change": delayed_perf["conflicts_count"] - baseline_perf["conflicts_count"],
            "impact_severity": self._classify_impact_severity(baseline_perf, delayed_perf)
        }
    
    def _calculate_route_impact(self, original: Dict, rerouted: Dict) -> Dict[str, Any]:
        """Calculate the impact of route changes."""
        original_perf = original["performance_summary"]
        rerouted_perf = rerouted["performance_summary"]
        
        return {
            "throughput_change": rerouted_perf["throughput"] - original_perf["throughput"],
            "delay_change": rerouted_perf["average_delay"] - original_perf["average_delay"],
            "efficiency_change": (rerouted_perf["completed_trains"] / rerouted_perf["total_trains"]) - 
                                (original_perf["completed_trains"] / original_perf["total_trains"]),
            "route_optimization_score": self._calculate_route_score(rerouted_perf)
        }
    
    def _analyze_capacity_limits(self, scenarios: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze system capacity limits from different load scenarios."""
        throughputs = []
        delays = []
        load_factors = []
        
        for scenario_name, scenario_data in scenarios.items():
            load_factor = scenario_data["load_factor"]
            perf = scenario_data["result"]["performance_summary"]
            
            throughputs.append(perf["throughput"])
            delays.append(perf["average_delay"])
            load_factors.append(load_factor)
        
        # Find optimal capacity point
        optimal_load = self._find_optimal_capacity(load_factors, throughputs, delays)
        
        return {
            "optimal_load_factor": optimal_load,
            "max_throughput": max(throughputs),
            "capacity_utilization_curve": list(zip(load_factors, throughputs)),
            "delay_curve": list(zip(load_factors, delays)),
            "bottleneck_analysis": self._identify_bottlenecks(scenarios)
        }
    
    def _analyze_weather_impact(self, scenarios: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze the impact of different weather conditions."""
        weather_impacts = {}
        
        clear_baseline = scenarios.get("clear", {}).get("result", {}).get("performance_summary", {})
        
        for condition, scenario_data in scenarios.items():
            if condition == "clear":
                continue
            
            perf = scenario_data["result"]["performance_summary"]
            impact_factor = scenario_data["weather_condition"]["impact_factor"]
            
            weather_impacts[condition] = {
                "throughput_reduction": clear_baseline.get("throughput", 0) - perf.get("throughput", 0),
                "delay_increase": perf.get("average_delay", 0) - clear_baseline.get("average_delay", 0),
                "impact_factor": impact_factor,
                "severity": self._classify_weather_severity(impact_factor)
            }
        
        return weather_impacts
    
    def _calculate_priority_impact(self, original: Dict, modified: Dict) -> Dict[str, Any]:
        """Calculate the impact of priority changes."""
        original_perf = original["performance_summary"]
        modified_perf = modified["performance_summary"]
        
        return {
            "throughput_change": modified_perf["throughput"] - original_perf["throughput"],
            "delay_redistribution": self._analyze_delay_redistribution(original, modified),
            "priority_effectiveness": self._calculate_priority_effectiveness(modified_perf),
            "fairness_score": self._calculate_fairness_score(modified)
        }
    
    def _calculate_performance_metrics(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate comprehensive performance metrics."""
        perf = result["performance_summary"]
        
        return {
            "efficiency_score": perf["completed_trains"] / perf["total_trains"] if perf["total_trains"] > 0 else 0,
            "punctuality_score": max(0, 1 - (perf["average_delay"] / 60)),  # Normalize to 0-1
            "throughput_score": min(1, perf["throughput"] / 20),  # Assume max 20 trains/hour
            "conflict_resolution_score": max(0, 1 - (perf["conflicts_count"] / perf["total_trains"])),
            "overall_score": self._calculate_overall_score(perf)
        }
    
    # Recommendation generation methods
    def _generate_delay_recommendations(self, impact: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on delay impact analysis."""
        recommendations = []
        
        if impact["throughput_change"] < -2:
            recommendations.append("Consider implementing holding strategies to prevent cascade delays")
        
        if impact["average_delay_change"] > 10:
            recommendations.append("Activate alternative routing for non-critical trains")
        
        if impact["conflicts_change"] > 2:
            recommendations.append("Increase safety buffers between train movements")
        
        if impact["impact_severity"] == "high":
            recommendations.append("Consider emergency protocols and passenger communication")
        
        return recommendations
    
    def _generate_route_recommendations(self, impact: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on route change analysis."""
        recommendations = []
        
        if impact["throughput_change"] > 1:
            recommendations.append("Route change improves overall throughput - implement permanently")
        
        if impact["delay_change"] < -5:
            recommendations.append("Significant delay reduction achieved - monitor for stability")
        
        if impact["efficiency_change"] < -0.1:
            recommendations.append("Route change reduces efficiency - consider alternatives")
        
        return recommendations
    
    def _generate_capacity_recommendations(self, analysis: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on capacity analysis."""
        recommendations = []
        
        optimal_load = analysis["optimal_load_factor"]
        
        if optimal_load < 0.8:
            recommendations.append("System has capacity for additional trains")
        elif optimal_load > 1.2:
            recommendations.append("System is over capacity - reduce train frequency or add infrastructure")
        
        recommendations.append(f"Optimal load factor is {optimal_load:.1f} - maintain below this level")
        
        if analysis.get("bottleneck_analysis"):
            recommendations.append("Address identified bottlenecks to improve capacity")
        
        return recommendations
    
    def _generate_weather_recommendations(self, analysis: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on weather impact analysis."""
        recommendations = []
        
        for condition, impact in analysis.items():
            if impact["severity"] == "high":
                recommendations.append(f"Implement special protocols for {condition} conditions")
            elif impact["severity"] == "medium":
                recommendations.append(f"Increase monitoring during {condition} weather")
        
        return recommendations
    
    def _generate_priority_recommendations(self, impact: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on priority change analysis."""
        recommendations = []
        
        if impact["priority_effectiveness"] > 0.8:
            recommendations.append("Priority change is effective - maintain new priorities")
        
        if impact["fairness_score"] < 0.6:
            recommendations.append("Priority change affects system fairness - review impact on all trains")
        
        return recommendations
    
    def _generate_standard_recommendations(self, result: Dict[str, Any]) -> List[str]:
        """Generate standard recommendations based on simulation results."""
        recommendations = []
        metrics = result.get("performance_metrics", {})
        
        if metrics.get("efficiency_score", 0) < 0.8:
            recommendations.append("Improve train scheduling to increase efficiency")
        
        if metrics.get("punctuality_score", 0) < 0.7:
            recommendations.append("Focus on reducing delays to improve punctuality")
        
        if metrics.get("conflict_resolution_score", 0) < 0.8:
            recommendations.append("Enhance conflict detection and resolution procedures")
        
        return recommendations
    
    # Helper methods for analysis
    def _classify_impact_severity(self, baseline: Dict, impacted: Dict) -> str:
        """Classify the severity of impact."""
        delay_increase = impacted["average_delay"] - baseline["average_delay"]
        throughput_decrease = baseline["throughput"] - impacted["throughput"]
        
        if delay_increase > 20 or throughput_decrease > 5:
            return "high"
        elif delay_increase > 10 or throughput_decrease > 2:
            return "medium"
        else:
            return "low"
    
    def _classify_weather_severity(self, impact_factor: float) -> str:
        """Classify weather impact severity."""
        if impact_factor > 0.6:
            return "high"
        elif impact_factor > 0.3:
            return "medium"
        else:
            return "low"
    
    def _find_optimal_capacity(self, load_factors: List[float], 
                              throughputs: List[float], delays: List[float]) -> float:
        """Find the optimal capacity load factor."""
        # Simple heuristic: find the point where throughput/delay ratio is maximized
        ratios = [t / max(d, 1) for t, d in zip(throughputs, delays)]
        optimal_index = ratios.index(max(ratios))
        return load_factors[optimal_index]
    
    def _identify_bottlenecks(self, scenarios: Dict[str, Any]) -> List[str]:
        """Identify system bottlenecks from capacity analysis."""
        # Simplified bottleneck identification
        bottlenecks = []
        
        # Check if throughput plateaus at high load
        high_load_scenarios = [s for s in scenarios.values() if s["load_factor"] >= 1.0]
        if len(high_load_scenarios) >= 2:
            throughputs = [s["result"]["performance_summary"]["throughput"] for s in high_load_scenarios]
            if max(throughputs) - min(throughputs) < 1:  # Throughput plateau
                bottlenecks.append("Track capacity limitation")
        
        return bottlenecks
    
    def _calculate_route_score(self, performance: Dict[str, Any]) -> float:
        """Calculate a score for route optimization."""
        # Weighted combination of metrics
        efficiency = performance["completed_trains"] / performance["total_trains"]
        delay_penalty = max(0, 1 - (performance["average_delay"] / 30))
        throughput_score = min(1, performance["throughput"] / 15)
        
        return (efficiency * 0.4 + delay_penalty * 0.3 + throughput_score * 0.3)
    
    def _analyze_delay_redistribution(self, original: Dict, modified: Dict) -> Dict[str, Any]:
        """Analyze how delays are redistributed after priority changes."""
        # Simplified analysis - in real implementation, would track individual train delays
        return {
            "high_priority_delay_change": -5,  # Assumption: high priority trains have less delay
            "low_priority_delay_change": 3,    # Assumption: low priority trains have more delay
            "redistribution_effectiveness": 0.7
        }
    
    def _calculate_priority_effectiveness(self, performance: Dict[str, Any]) -> float:
        """Calculate how effective the priority system is."""
        # Simplified calculation based on overall performance
        base_score = performance["completed_trains"] / performance["total_trains"]
        delay_penalty = performance["average_delay"] / 60
        return max(0, base_score - delay_penalty)
    
    def _calculate_fairness_score(self, result: Dict[str, Any]) -> float:
        """Calculate a fairness score for the scheduling."""
        # Simplified fairness calculation
        # In real implementation, would analyze delay distribution across train types/priorities
        return 0.75  # Placeholder
    
    def _calculate_overall_score(self, performance: Dict[str, Any]) -> float:
        """Calculate an overall performance score."""
        efficiency = performance["completed_trains"] / performance["total_trains"]
        delay_penalty = max(0, 1 - (performance["average_delay"] / 60))
        throughput_score = min(1, performance["throughput"] / 20)
        conflict_penalty = max(0, 1 - (performance["conflicts_count"] / performance["total_trains"]))
        
        return (efficiency * 0.3 + delay_penalty * 0.3 + throughput_score * 0.2 + conflict_penalty * 0.2)
    
    def get_cached_scenario(self, scenario_id: str) -> Optional[Dict[str, Any]]:
        """Get a cached scenario result."""
        return self.scenario_cache.get(scenario_id)
    
    def list_cached_scenarios(self) -> List[str]:
        """List all cached scenario IDs."""
        return list(self.scenario_cache.keys())
    
    def clear_scenario_cache(self):
        """Clear the scenario cache."""
        self.scenario_cache.clear()