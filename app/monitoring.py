"""
Monitoring and KPI tracking system for train traffic control.
"""
import asyncio
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum
import json
import statistics

from data.models import (
    Train, TrainStatus, PerformanceMetrics, Decision, 
    OptimizationResult, WeatherCondition
)

logger = logging.getLogger(__name__)


class AlertLevel(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"
    EMERGENCY = "emergency"


class MetricType(str, Enum):
    THROUGHPUT = "throughput"
    DELAY = "delay"
    PUNCTUALITY = "punctuality"
    UTILIZATION = "utilization"
    CONFLICTS = "conflicts"
    RESOLUTION_TIME = "resolution_time"
    AI_ACCURACY = "ai_accuracy"
    SYSTEM_PERFORMANCE = "system_performance"


@dataclass
class Alert:
    """System alert definition."""
    id: str
    timestamp: datetime
    level: AlertLevel
    metric_type: MetricType
    section_id: str
    message: str
    current_value: float
    threshold_value: float
    recommended_action: str
    auto_resolved: bool = False
    acknowledged: bool = False
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[datetime] = None


@dataclass
class KPITarget:
    """KPI target definition."""
    metric_type: MetricType
    target_value: float
    warning_threshold: float
    critical_threshold: float
    unit: str
    higher_is_better: bool = True


@dataclass
class SystemHealth:
    """Overall system health metrics."""
    timestamp: datetime
    overall_score: float  # 0-1 scale
    component_scores: Dict[str, float]
    active_alerts: int
    critical_alerts: int
    system_availability: float
    response_time_ms: float
    memory_usage_mb: float
    cpu_usage_percent: float


class KPITracker:
    """Tracks and analyzes Key Performance Indicators."""
    
    def __init__(self):
        self.kpi_targets = self._initialize_kpi_targets()
        self.metric_history: Dict[str, List[Dict[str, Any]]] = {}
        self.alerts: List[Alert] = []
        self.active_alerts: Dict[str, Alert] = {}
        
    def _initialize_kpi_targets(self) -> Dict[MetricType, KPITarget]:
        """Initialize KPI targets and thresholds."""
        return {
            MetricType.THROUGHPUT: KPITarget(
                metric_type=MetricType.THROUGHPUT,
                target_value=15.0,
                warning_threshold=12.0,
                critical_threshold=8.0,
                unit="trains/hour",
                higher_is_better=True
            ),
            MetricType.DELAY: KPITarget(
                metric_type=MetricType.DELAY,
                target_value=5.0,
                warning_threshold=10.0,
                critical_threshold=20.0,
                unit="minutes",
                higher_is_better=False
            ),
            MetricType.PUNCTUALITY: KPITarget(
                metric_type=MetricType.PUNCTUALITY,
                target_value=0.85,
                warning_threshold=0.75,
                critical_threshold=0.65,
                unit="percentage",
                higher_is_better=True
            ),
            MetricType.UTILIZATION: KPITarget(
                metric_type=MetricType.UTILIZATION,
                target_value=0.75,
                warning_threshold=0.90,
                critical_threshold=0.95,
                unit="percentage",
                higher_is_better=True
            ),
            MetricType.CONFLICTS: KPITarget(
                metric_type=MetricType.CONFLICTS,
                target_value=2.0,
                warning_threshold=5.0,
                critical_threshold=10.0,
                unit="conflicts/hour",
                higher_is_better=False
            ),
            MetricType.RESOLUTION_TIME: KPITarget(
                metric_type=MetricType.RESOLUTION_TIME,
                target_value=2.0,
                warning_threshold=5.0,
                critical_threshold=10.0,
                unit="minutes",
                higher_is_better=False
            ),
            MetricType.AI_ACCURACY: KPITarget(
                metric_type=MetricType.AI_ACCURACY,
                target_value=0.85,
                warning_threshold=0.75,
                critical_threshold=0.65,
                unit="percentage",
                higher_is_better=True
            )
        }
    
    def record_metric(self, section_id: str, metric_type: MetricType, 
                     value: float, timestamp: Optional[datetime] = None):
        """Record a metric value."""
        if timestamp is None:
            timestamp = datetime.now()
        
        key = f"{section_id}_{metric_type.value}"
        
        if key not in self.metric_history:
            self.metric_history[key] = []
        
        metric_record = {
            "timestamp": timestamp.isoformat(),
            "value": value,
            "section_id": section_id,
            "metric_type": metric_type.value
        }
        
        self.metric_history[key].append(metric_record)
        
        # Keep only last 1000 records per metric
        if len(self.metric_history[key]) > 1000:
            self.metric_history[key] = self.metric_history[key][-1000:]
        
        # Check for alerts
        self._check_metric_thresholds(section_id, metric_type, value, timestamp)
    
    def _check_metric_thresholds(self, section_id: str, metric_type: MetricType, 
                                value: float, timestamp: datetime):
        """Check if metric value triggers any alerts."""
        if metric_type not in self.kpi_targets:
            return
        
        target = self.kpi_targets[metric_type]
        alert_key = f"{section_id}_{metric_type.value}"
        
        # Determine alert level
        alert_level = None
        threshold_value = None
        
        if target.higher_is_better:
            if value < target.critical_threshold:
                alert_level = AlertLevel.CRITICAL
                threshold_value = target.critical_threshold
            elif value < target.warning_threshold:
                alert_level = AlertLevel.WARNING
                threshold_value = target.warning_threshold
        else:
            if value > target.critical_threshold:
                alert_level = AlertLevel.CRITICAL
                threshold_value = target.critical_threshold
            elif value > target.warning_threshold:
                alert_level = AlertLevel.WARNING
                threshold_value = target.warning_threshold
        
        # Handle alert
        if alert_level:
            if alert_key not in self.active_alerts:
                # Create new alert
                alert = Alert(
                    id=f"alert_{timestamp.timestamp()}_{section_id}_{metric_type.value}",
                    timestamp=timestamp,
                    level=alert_level,
                    metric_type=metric_type,
                    section_id=section_id,
                    message=self._generate_alert_message(metric_type, value, target, alert_level),
                    current_value=value,
                    threshold_value=threshold_value,
                    recommended_action=self._generate_recommended_action(metric_type, alert_level)
                )
                
                self.alerts.append(alert)
                self.active_alerts[alert_key] = alert
                
                logger.warning(f"Alert triggered: {alert.message}")
        else:
            # Clear existing alert if metric is back to normal
            if alert_key in self.active_alerts:
                alert = self.active_alerts[alert_key]
                alert.auto_resolved = True
                del self.active_alerts[alert_key]
                
                logger.info(f"Alert auto-resolved: {alert.message}")
    
    def _generate_alert_message(self, metric_type: MetricType, value: float, 
                               target: KPITarget, level: AlertLevel) -> str:
        """Generate alert message."""
        direction = "below" if target.higher_is_better else "above"
        threshold = target.critical_threshold if level == AlertLevel.CRITICAL else target.warning_threshold
        
        return (f"{metric_type.value.title()} is {direction} threshold: "
                f"{value:.2f} {target.unit} (threshold: {threshold:.2f} {target.unit})")
    
    def _generate_recommended_action(self, metric_type: MetricType, level: AlertLevel) -> str:
        """Generate recommended action for alert."""
        actions = {
            MetricType.THROUGHPUT: {
                AlertLevel.WARNING: "Monitor train scheduling and consider optimization",
                AlertLevel.CRITICAL: "Implement immediate capacity management measures"
            },
            MetricType.DELAY: {
                AlertLevel.WARNING: "Review delay causes and implement mitigation strategies",
                AlertLevel.CRITICAL: "Activate emergency protocols and rerouting procedures"
            },
            MetricType.PUNCTUALITY: {
                AlertLevel.WARNING: "Analyze schedule adherence and adjust timing",
                AlertLevel.CRITICAL: "Implement priority-based scheduling immediately"
            },
            MetricType.UTILIZATION: {
                AlertLevel.WARNING: "Monitor capacity usage and prepare overflow procedures",
                AlertLevel.CRITICAL: "Activate capacity overflow protocols immediately"
            },
            MetricType.CONFLICTS: {
                AlertLevel.WARNING: "Review conflict resolution procedures",
                AlertLevel.CRITICAL: "Implement enhanced safety measures and conflict prevention"
            }
        }
        
        return actions.get(metric_type, {}).get(level, "Review system performance and take appropriate action")
    
    def get_kpi_summary(self, section_id: str, hours: int = 24) -> Dict[str, Any]:
        """Get KPI summary for a section."""
        since = datetime.now() - timedelta(hours=hours)
        summary = {}
        
        for metric_type in MetricType:
            key = f"{section_id}_{metric_type.value}"
            
            if key in self.metric_history:
                recent_records = [
                    r for r in self.metric_history[key]
                    if datetime.fromisoformat(r["timestamp"]) >= since
                ]
                
                if recent_records:
                    values = [r["value"] for r in recent_records]
                    target = self.kpi_targets.get(metric_type)
                    
                    summary[metric_type.value] = {
                        "current": values[-1],
                        "average": statistics.mean(values),
                        "min": min(values),
                        "max": max(values),
                        "trend": self._calculate_trend(values),
                        "target": target.target_value if target else None,
                        "status": self._get_metric_status(values[-1], target) if target else "unknown"
                    }
        
        return summary
    
    def _calculate_trend(self, values: List[float]) -> str:
        """Calculate trend direction for a list of values."""
        if len(values) < 2:
            return "stable"
        
        # Compare recent values with older values
        recent_avg = statistics.mean(values[-3:]) if len(values) >= 3 else values[-1]
        older_avg = statistics.mean(values[:3]) if len(values) >= 3 else values[0]
        
        if recent_avg > older_avg * 1.05:
            return "increasing"
        elif recent_avg < older_avg * 0.95:
            return "decreasing"
        else:
            return "stable"
    
    def _get_metric_status(self, value: float, target: KPITarget) -> str:
        """Get status of a metric compared to its target."""
        if target.higher_is_better:
            if value >= target.target_value:
                return "good"
            elif value >= target.warning_threshold:
                return "acceptable"
            elif value >= target.critical_threshold:
                return "warning"
            else:
                return "critical"
        else:
            if value <= target.target_value:
                return "good"
            elif value <= target.warning_threshold:
                return "acceptable"
            elif value <= target.critical_threshold:
                return "warning"
            else:
                return "critical"
    
    def get_active_alerts(self, section_id: Optional[str] = None) -> List[Alert]:
        """Get active alerts, optionally filtered by section."""
        alerts = list(self.active_alerts.values())
        
        if section_id:
            alerts = [a for a in alerts if a.section_id == section_id]
        
        return sorted(alerts, key=lambda a: (a.level.value, a.timestamp), reverse=True)
    
    def acknowledge_alert(self, alert_id: str, user_id: str) -> bool:
        """Acknowledge an alert."""
        for alert in self.active_alerts.values():
            if alert.id == alert_id:
                alert.acknowledged = True
                alert.acknowledged_by = user_id
                alert.acknowledged_at = datetime.now()
                return True
        
        return False


class SystemMonitor:
    """Monitors overall system health and performance."""
    
    def __init__(self):
        self.health_history: List[SystemHealth] = []
        self.component_monitors: Dict[str, Any] = {}
        self.is_monitoring = False
    
    async def start_monitoring(self):
        """Start system monitoring."""
        self.is_monitoring = True
        logger.info("System monitoring started")
        
        while self.is_monitoring:
            try:
                health = await self._collect_system_health()
                self.health_history.append(health)
                
                # Keep only last 1000 health records
                if len(self.health_history) > 1000:
                    self.health_history = self.health_history[-1000:]
                
                # Check for system-level issues
                await self._check_system_health(health)
                
                # Wait before next check
                await asyncio.sleep(60)  # Check every minute
                
            except Exception as e:
                logger.error(f"Error in system monitoring: {str(e)}")
                await asyncio.sleep(60)
    
    def stop_monitoring(self):
        """Stop system monitoring."""
        self.is_monitoring = False
        logger.info("System monitoring stopped")
    
    async def _collect_system_health(self) -> SystemHealth:
        """Collect current system health metrics."""
        import psutil
        import time
        
        start_time = time.time()
        
        # Basic system metrics
        memory_usage = psutil.virtual_memory().used / (1024 * 1024)  # MB
        cpu_usage = psutil.cpu_percent(interval=1)
        
        # Component scores (simplified)
        component_scores = {
            "optimization_engine": 0.95,  # Would be calculated from actual performance
            "ml_models": 0.88,
            "database": 0.92,
            "api_layer": 0.96,
            "websocket_manager": 0.90,
            "integration_layer": 0.85
        }
        
        # Calculate overall score
        overall_score = statistics.mean(component_scores.values())
        
        # Response time
        response_time = (time.time() - start_time) * 1000
        
        return SystemHealth(
            timestamp=datetime.now(),
            overall_score=overall_score,
            component_scores=component_scores,
            active_alerts=0,  # Would be from KPI tracker
            critical_alerts=0,
            system_availability=0.999,  # Would be calculated from uptime
            response_time_ms=response_time,
            memory_usage_mb=memory_usage,
            cpu_usage_percent=cpu_usage
        )
    
    async def _check_system_health(self, health: SystemHealth):
        """Check system health and trigger alerts if needed."""
        if health.overall_score < 0.8:
            logger.warning(f"System health degraded: {health.overall_score:.2f}")
        
        if health.cpu_usage_percent > 80:
            logger.warning(f"High CPU usage: {health.cpu_usage_percent:.1f}%")
        
        if health.memory_usage_mb > 2000:  # 2GB threshold
            logger.warning(f"High memory usage: {health.memory_usage_mb:.1f} MB")
        
        if health.response_time_ms > 1000:  # 1 second threshold
            logger.warning(f"High response time: {health.response_time_ms:.1f} ms")
    
    def get_current_health(self) -> Optional[SystemHealth]:
        """Get current system health."""
        return self.health_history[-1] if self.health_history else None
    
    def get_health_history(self, hours: int = 24) -> List[SystemHealth]:
        """Get system health history."""
        since = datetime.now() - timedelta(hours=hours)
        
        return [
            h for h in self.health_history
            if h.timestamp >= since
        ]


class PerformanceAnalyzer:
    """Analyzes performance patterns and provides insights."""
    
    def __init__(self, kpi_tracker: KPITracker):
        self.kpi_tracker = kpi_tracker
    
    def analyze_performance_trends(self, section_id: str, days: int = 7) -> Dict[str, Any]:
        """Analyze performance trends over time."""
        since = datetime.now() - timedelta(days=days)
        trends = {}
        
        for metric_type in MetricType:
            key = f"{section_id}_{metric_type.value}"
            
            if key in self.kpi_tracker.metric_history:
                records = [
                    r for r in self.kpi_tracker.metric_history[key]
                    if datetime.fromisoformat(r["timestamp"]) >= since
                ]
                
                if len(records) >= 2:
                    values = [r["value"] for r in records]
                    timestamps = [datetime.fromisoformat(r["timestamp"]) for r in records]
                    
                    trends[metric_type.value] = {
                        "direction": self.kpi_tracker._calculate_trend(values),
                        "volatility": self._calculate_volatility(values),
                        "correlation_with_time": self._calculate_time_correlation(values, timestamps),
                        "performance_score": self._calculate_performance_score(metric_type, values)
                    }
        
        return trends
    
    def _calculate_volatility(self, values: List[float]) -> float:
        """Calculate volatility (standard deviation / mean)."""
        if len(values) < 2:
            return 0.0
        
        mean_val = statistics.mean(values)
        if mean_val == 0:
            return 0.0
        
        std_dev = statistics.stdev(values)
        return std_dev / mean_val
    
    def _calculate_time_correlation(self, values: List[float], timestamps: List[datetime]) -> float:
        """Calculate correlation between values and time (simplified)."""
        if len(values) < 3:
            return 0.0
        
        # Simple linear correlation approximation
        time_numeric = [(t - timestamps[0]).total_seconds() for t in timestamps]
        
        # Pearson correlation coefficient (simplified)
        n = len(values)
        sum_x = sum(time_numeric)
        sum_y = sum(values)
        sum_xy = sum(x * y for x, y in zip(time_numeric, values))
        sum_x2 = sum(x * x for x in time_numeric)
        sum_y2 = sum(y * y for y in values)
        
        denominator = ((n * sum_x2 - sum_x * sum_x) * (n * sum_y2 - sum_y * sum_y)) ** 0.5
        
        if denominator == 0:
            return 0.0
        
        correlation = (n * sum_xy - sum_x * sum_y) / denominator
        return max(-1.0, min(1.0, correlation))
    
    def _calculate_performance_score(self, metric_type: MetricType, values: List[float]) -> float:
        """Calculate overall performance score for a metric."""
        if not values or metric_type not in self.kpi_tracker.kpi_targets:
            return 0.5
        
        target = self.kpi_tracker.kpi_targets[metric_type]
        recent_avg = statistics.mean(values[-10:]) if len(values) >= 10 else statistics.mean(values)
        
        if target.higher_is_better:
            if recent_avg >= target.target_value:
                return 1.0
            elif recent_avg >= target.warning_threshold:
                return 0.7
            elif recent_avg >= target.critical_threshold:
                return 0.4
            else:
                return 0.1
        else:
            if recent_avg <= target.target_value:
                return 1.0
            elif recent_avg <= target.warning_threshold:
                return 0.7
            elif recent_avg <= target.critical_threshold:
                return 0.4
            else:
                return 0.1
    
    def generate_insights(self, section_id: str) -> List[str]:
        """Generate performance insights and recommendations."""
        insights = []
        trends = self.analyze_performance_trends(section_id)
        
        for metric_name, trend_data in trends.items():
            direction = trend_data["direction"]
            volatility = trend_data["volatility"]
            performance_score = trend_data["performance_score"]
            
            if performance_score < 0.5:
                insights.append(f"{metric_name.title()} performance is below acceptable levels")
            
            if direction == "decreasing" and metric_name in ["throughput", "punctuality"]:
                insights.append(f"{metric_name.title()} is showing a declining trend")
            
            if direction == "increasing" and metric_name in ["delay", "conflicts"]:
                insights.append(f"{metric_name.title()} is showing an increasing trend - attention needed")
            
            if volatility > 0.3:
                insights.append(f"{metric_name.title()} shows high volatility - system may be unstable")
        
        return insights
    
    def predict_future_performance(self, section_id: str, hours_ahead: int = 4) -> Dict[str, Any]:
        """Predict future performance based on trends (simplified)."""
        predictions = {}
        trends = self.analyze_performance_trends(section_id)
        
        for metric_name, trend_data in trends.items():
            key = f"{section_id}_{metric_name}"
            
            if key in self.kpi_tracker.metric_history:
                recent_values = [
                    r["value"] for r in self.kpi_tracker.metric_history[key][-10:]
                ]
                
                if recent_values:
                    current_value = recent_values[-1]
                    trend_direction = trend_data["direction"]
                    
                    # Simple trend-based prediction
                    if trend_direction == "increasing":
                        predicted_change = statistics.mean(recent_values) * 0.1
                    elif trend_direction == "decreasing":
                        predicted_change = -statistics.mean(recent_values) * 0.1
                    else:
                        predicted_change = 0
                    
                    predicted_value = current_value + predicted_change
                    confidence = 0.7 if trend_data["volatility"] < 0.2 else 0.4
                    
                    predictions[metric_name] = {
                        "current_value": current_value,
                        "predicted_value": predicted_value,
                        "change": predicted_change,
                        "confidence": confidence,
                        "time_horizon_hours": hours_ahead
                    }
        
        return predictions


# Global instances
kpi_tracker = KPITracker()
system_monitor = SystemMonitor()
performance_analyzer = PerformanceAnalyzer(kpi_tracker)