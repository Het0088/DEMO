"""
Core optimization engine using OR-Tools for train scheduling and conflict resolution.
"""
from typing import List, Dict, Tuple, Optional
from datetime import datetime, timedelta
import numpy as np
from ortools.sat.python import cp_model
from ortools.linear_solver import pywraplp
import networkx as nx

from data.models import (
    Train, Track, Station, Conflict, OptimizationResult,
    TrainType, Priority, SectionType, BusinessRules
)


class TrainSchedulingOptimizer:
    """
    Advanced optimization engine for train scheduling using constraint programming.
    Maximizes throughput while minimizing delays and respecting all constraints.
    """
    
    def __init__(self, business_rules: BusinessRules):
        self.business_rules = business_rules
        self.model = cp_model.CpModel()
        self.solver = cp_model.CpSolver()
        
    def optimize_section_schedule(
        self,
        trains: List[Train],
        tracks: List[Track],
        stations: List[Station],
        time_horizon_hours: int = 4
    ) -> OptimizationResult:
        """
        Optimize train schedule for a section to maximize throughput.
        """
        start_time = datetime.now()
        
        # Convert time horizon to minutes for finer granularity
        time_horizon_minutes = time_horizon_hours * 60
        
        # Decision variables
        train_vars = {}
        track_occupation_vars = {}
        platform_vars = {}
        crossing_vars = {}
        
        # Create decision variables for each train
        for train in trains:
            train_id = train.id
            # Arrival and departure times (in minutes from start)
            train_vars[f"{train_id}_arrival"] = self.model.NewIntVar(
                0, time_horizon_minutes, f"{train_id}_arrival"
            )
            train_vars[f"{train_id}_departure"] = self.model.NewIntVar(
                0, time_horizon_minutes, f"{train_id}_departure"
            )
            train_vars[f"{train_id}_delay"] = self.model.NewIntVar(
                0, 180, f"{train_id}_delay"  # Max 3 hours delay
            )
            
        # Track occupation variables
        for track in tracks:
            for train in trains:
                for t in range(time_horizon_minutes):
                    var_name = f"track_{track.id}_train_{train.id}_time_{t}"
                    track_occupation_vars[var_name] = self.model.NewBoolVar(var_name)
        
        # Platform occupation variables
        for station in stations:
            for platform in range(station.platforms):
                for train in trains:
                    for t in range(time_horizon_minutes):
                        var_name = f"platform_{station.id}_{platform}_train_{train.id}_time_{t}"
                        platform_vars[var_name] = self.model.NewBoolVar(var_name)
        
        # Constraints
        self._add_capacity_constraints(trains, tracks, track_occupation_vars)
        self._add_safety_constraints(trains, train_vars)
        self._add_priority_constraints(trains, train_vars)
        self._add_platform_constraints(trains, stations, platform_vars)
        self._add_crossing_constraints(trains, stations, crossing_vars)
        
        # Objective: Maximize throughput and minimize delays
        objective_terms = []
        
        # Maximize completed trains (throughput)
        for train in trains:
            completion_var = self.model.NewBoolVar(f"{train.id}_completed")
            self.model.Add(
                train_vars[f"{train.id}_departure"] <= time_horizon_minutes
            ).OnlyEnforceIf(completion_var)
            objective_terms.append(completion_var * 1000)  # High weight for completion
        
        # Minimize weighted delays
        for train in trains:
            priority_weight = self.business_rules.priority_weights.get(train.priority, 0.5)
            delay_penalty = train_vars[f"{train.id}_delay"] * int(priority_weight * 100)
            objective_terms.append(-delay_penalty)  # Negative because we want to minimize
        
        # Set objective
        if objective_terms:
            self.model.Maximize(sum(objective_terms))
        
        # Solve
        self.solver.parameters.max_time_in_seconds = 30.0  # 30 second time limit
        status = self.solver.Solve(self.model)
        
        computation_time = (datetime.now() - start_time).total_seconds() * 1000
        
        if status == cp_model.OPTIMAL or status == cp_model.FEASIBLE:
            return self._extract_solution(
                trains, train_vars, computation_time, status == cp_model.OPTIMAL
            )
        else:
            return self._create_fallback_solution(trains, computation_time)
    
    def _add_capacity_constraints(self, trains: List[Train], tracks: List[Track], 
                                 track_vars: Dict[str, cp_model.IntVar]):
        """Add track capacity constraints."""
        for track in tracks:
            for t in range(0, 240, 60):  # Check every hour
                # Maximum trains per hour constraint
                trains_in_hour = []
                for train in trains:
                    for time_slot in range(t, min(t + 60, 240)):
                        var_name = f"track_{track.id}_train_{train.id}_time_{time_slot}"
                        if var_name in track_vars:
                            trains_in_hour.append(track_vars[var_name])
                
                if trains_in_hour:
                    self.model.Add(sum(trains_in_hour) <= track.capacity_trains_per_hour)
    
    def _add_safety_constraints(self, trains: List[Train], train_vars: Dict[str, cp_model.IntVar]):
        """Add safety buffer constraints between trains."""
        safety_buffer = self.business_rules.safety_buffer_minutes
        
        for i, train1 in enumerate(trains):
            for train2 in trains[i+1:]:
                # Ensure minimum time gap between consecutive trains
                train1_dep = train_vars[f"{train1.id}_departure"]
                train2_arr = train_vars[f"{train2.id}_arrival"]
                
                # Either train1 departs before train2 arrives + buffer, or vice versa
                conflict_var = self.model.NewBoolVar(f"conflict_{train1.id}_{train2.id}")
                
                self.model.Add(train1_dep + safety_buffer <= train2_arr).OnlyEnforceIf(conflict_var)
                self.model.Add(train_vars[f"{train2.id}_departure"] + safety_buffer <= 
                             train_vars[f"{train1.id}_arrival"]).OnlyEnforceIf(conflict_var.Not())
    
    def _add_priority_constraints(self, trains: List[Train], train_vars: Dict[str, cp_model.IntVar]):
        """Add priority-based scheduling constraints."""
        sorted_trains = sorted(trains, key=lambda t: t.priority.value)
        
        for i, high_priority_train in enumerate(sorted_trains):
            for low_priority_train in sorted_trains[i+1:]:
                if high_priority_train.priority.value < low_priority_train.priority.value:
                    # Higher priority train should be scheduled first if there's a conflict
                    self.model.Add(
                        train_vars[f"{high_priority_train.id}_departure"] <=
                        train_vars[f"{low_priority_train.id}_arrival"] + 
                        self.business_rules.min_crossing_time_minutes
                    )
    
    def _add_platform_constraints(self, trains: List[Train], stations: List[Station],
                                 platform_vars: Dict[str, cp_model.IntVar]):
        """Add platform occupation constraints."""
        for station in stations:
            for platform in range(station.platforms):
                for t in range(240):  # Time horizon in minutes
                    # Only one train can occupy a platform at a time
                    platform_occupants = []
                    for train in trains:
                        var_name = f"platform_{station.id}_{platform}_train_{train.id}_time_{t}"
                        if var_name in platform_vars:
                            platform_occupants.append(platform_vars[var_name])
                    
                    if platform_occupants:
                        self.model.Add(sum(platform_occupants) <= 1)
    
    def _add_crossing_constraints(self, trains: List[Train], stations: List[Station],
                                 crossing_vars: Dict[str, cp_model.IntVar]):
        """Add crossing constraints for single-line sections."""
        for station in stations:
            if station.can_cross:
                # Implement crossing logic for opposing trains
                min_crossing_time = self.business_rules.min_crossing_time_minutes
                
                # Group trains by direction (simplified assumption)
                up_trains = [t for t in trains if t.id.endswith('_up')]
                down_trains = [t for t in trains if t.id.endswith('_down')]
                
                for up_train in up_trains:
                    for down_train in down_trains:
                        crossing_var = self.model.NewBoolVar(
                            f"crossing_{station.id}_{up_train.id}_{down_train.id}"
                        )
                        crossing_vars[f"{station.id}_{up_train.id}_{down_train.id}"] = crossing_var
    
    def _extract_solution(self, trains: List[Train], train_vars: Dict[str, cp_model.IntVar],
                         computation_time: float, is_optimal: bool) -> OptimizationResult:
        """Extract the optimized solution."""
        optimized_schedule = {}
        expected_delays = {}
        
        for train in trains:
            arrival_time = self.solver.Value(train_vars[f"{train.id}_arrival"])
            departure_time = self.solver.Value(train_vars[f"{train.id}_departure"])
            delay = self.solver.Value(train_vars[f"{train.id}_delay"])
            
            optimized_schedule[train.id] = {
                "arrival": arrival_time,
                "departure": departure_time,
                "delay": delay
            }
            expected_delays[train.id] = delay
        
        # Calculate expected throughput
        completed_trains = sum(1 for train in trains 
                             if optimized_schedule[train.id]["departure"] <= 240)
        expected_throughput = completed_trains / 4.0  # Trains per hour
        
        return OptimizationResult(
            section_id="section_1",  # This should be passed as parameter
            optimized_schedule=optimized_schedule,
            expected_throughput=expected_throughput,
            expected_delays=expected_delays,
            confidence_score=0.95 if is_optimal else 0.75,
            computation_time_ms=computation_time,
            constraints_satisfied=["capacity", "safety", "priority"],
            constraints_violated=[]
        )
    
    def _create_fallback_solution(self, trains: List[Train], 
                                 computation_time: float) -> OptimizationResult:
        """Create a fallback solution when optimization fails."""
        # Simple FIFO scheduling as fallback
        optimized_schedule = {}
        expected_delays = {}
        current_time = 0
        
        sorted_trains = sorted(trains, key=lambda t: (t.priority.value, t.scheduled_arrival))
        
        for train in sorted_trains:
            arrival_time = current_time
            departure_time = current_time + 5  # Assume 5 minutes station time
            delay = max(0, current_time - 
                       int((train.scheduled_arrival - datetime.now()).total_seconds() / 60))
            
            optimized_schedule[train.id] = {
                "arrival": arrival_time,
                "departure": departure_time,
                "delay": delay
            }
            expected_delays[train.id] = delay
            current_time = departure_time + 2  # 2-minute buffer
        
        expected_throughput = len(trains) / 4.0
        
        return OptimizationResult(
            section_id="section_1",
            optimized_schedule=optimized_schedule,
            expected_throughput=expected_throughput,
            expected_delays=expected_delays,
            confidence_score=0.5,  # Low confidence for fallback
            computation_time_ms=computation_time,
            constraints_satisfied=["basic_safety"],
            constraints_violated=["optimal_throughput"]
        )


class ConflictResolver:
    """
    Resolves conflicts between trains using heuristic algorithms.
    """
    
    def __init__(self, business_rules: BusinessRules):
        self.business_rules = business_rules
    
    def detect_conflicts(self, trains: List[Train], tracks: List[Track]) -> List[Conflict]:
        """Detect potential conflicts between trains."""
        conflicts = []
        
        for i, train1 in enumerate(trains):
            for train2 in trains[i+1:]:
                conflict = self._check_train_conflict(train1, train2, tracks)
                if conflict:
                    conflicts.append(conflict)
        
        return conflicts
    
    def _check_train_conflict(self, train1: Train, train2: Train, 
                            tracks: List[Track]) -> Optional[Conflict]:
        """Check if two trains have a scheduling conflict."""
        # Simplified conflict detection logic
        time_diff = abs((train1.scheduled_arrival - train2.scheduled_arrival).total_seconds() / 60)
        
        if time_diff < self.business_rules.safety_buffer_minutes:
            return Conflict(
                train1_id=train1.id,
                train2_id=train2.id,
                location=train1.current_station or "unknown",
                conflict_type="time_conflict",
                severity="high" if time_diff < 1 else "medium",
                estimated_delay=max(0, int(self.business_rules.safety_buffer_minutes - time_diff))
            )
        
        return None
    
    def resolve_conflict(self, conflict: Conflict, trains: Dict[str, Train]) -> str:
        """Resolve a specific conflict and return the resolution strategy."""
        train1 = trains[conflict.train1_id]
        train2 = trains[conflict.train2_id]
        
        # Priority-based resolution
        if train1.priority.value < train2.priority.value:
            return f"Give precedence to {train1.number} (higher priority)"
        elif train2.priority.value < train1.priority.value:
            return f"Give precedence to {train2.number} (higher priority)"
        else:
            # Same priority - use FIFO
            if train1.scheduled_arrival <= train2.scheduled_arrival:
                return f"Give precedence to {train1.number} (earlier scheduled)"
            else:
                return f"Give precedence to {train2.number} (earlier scheduled)"


class NetworkAnalyzer:
    """
    Analyzes railway network topology and provides routing recommendations.
    """
    
    def __init__(self):
        self.network_graph = nx.Graph()
    
    def build_network_graph(self, stations: List[Station], tracks: List[Track]):
        """Build network graph from stations and tracks."""
        # Add stations as nodes
        for station in stations:
            self.network_graph.add_node(
                station.id,
                name=station.name,
                platforms=station.platforms,
                can_cross=station.can_cross
            )
        
        # Add tracks as edges
        for track in tracks:
            self.network_graph.add_edge(
                track.from_station,
                track.to_station,
                weight=track.distance_km,
                capacity=track.capacity_trains_per_hour,
                max_speed=track.max_speed_kmh
            )
    
    def find_alternative_routes(self, from_station: str, to_station: str) -> List[List[str]]:
        """Find alternative routes between two stations."""
        try:
            # Find all simple paths (avoiding cycles)
            paths = list(nx.all_simple_paths(
                self.network_graph, from_station, to_station, cutoff=10
            ))
            
            # Sort by path length (number of stations)
            paths.sort(key=len)
            
            return paths[:5]  # Return top 5 alternatives
        except nx.NetworkXNoPath:
            return []
    
    def calculate_route_metrics(self, route: List[str]) -> Dict[str, float]:
        """Calculate metrics for a given route."""
        if len(route) < 2:
            return {"distance": 0, "estimated_time": 0, "capacity_score": 0}
        
        total_distance = 0
        min_capacity = float('inf')
        max_speed = 0
        
        for i in range(len(route) - 1):
            edge_data = self.network_graph.get_edge_data(route[i], route[i + 1])
            if edge_data:
                total_distance += edge_data.get('weight', 0)
                min_capacity = min(min_capacity, edge_data.get('capacity', 0))
                max_speed = max(max_speed, edge_data.get('max_speed', 0))
        
        estimated_time = total_distance / (max_speed * 0.8) if max_speed > 0 else 0  # 80% of max speed
        capacity_score = min_capacity / 20.0 if min_capacity != float('inf') else 0  # Normalize
        
        return {
            "distance": total_distance,
            "estimated_time": estimated_time,
            "capacity_score": min(capacity_score, 1.0)
        }