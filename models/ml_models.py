"""
Machine learning models for train traffic prediction and decision support.
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor, GradientBoostingClassifier
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, accuracy_score
from typing import Dict, List, Tuple, Optional
import joblib
from datetime import datetime, timedelta
import logging

from data.models import Train, TrainType, Priority, WeatherCondition, PerformanceMetrics

logger = logging.getLogger(__name__)


class DelayPredictionModel:
    """
    Predicts train delays based on historical data and current conditions.
    """
    
    def __init__(self):
        self.model = RandomForestRegressor(
            n_estimators=100,
            max_depth=15,
            random_state=42,
            n_jobs=-1
        )
        self.scaler = StandardScaler()
        self.feature_columns = []
        self.is_trained = False
        
    def prepare_features(self, trains: List[Train], 
                        weather: Optional[WeatherCondition] = None,
                        historical_metrics: Optional[List[PerformanceMetrics]] = None) -> pd.DataFrame:
        """Prepare feature matrix for training or prediction."""
        features = []
        
        for train in trains:
            # Base features
            feature_row = {
                'train_type_express': 1 if train.type == TrainType.EXPRESS else 0,
                'train_type_local': 1 if train.type == TrainType.LOCAL else 0,
                'train_type_freight': 1 if train.type == TrainType.FREIGHT else 0,
                'priority': train.priority.value,
                'speed_kmh': train.speed_kmh,
                'length_meters': train.length_meters,
                'weight_tons': train.weight_tons,
                'hour_of_day': train.scheduled_arrival.hour,
                'day_of_week': train.scheduled_arrival.weekday(),
                'is_weekend': 1 if train.scheduled_arrival.weekday() >= 5 else 0,
                'current_delay': train.delay_minutes
            }
            
            # Weather features
            if weather:
                feature_row.update({
                    'weather_clear': 1 if weather.condition == 'clear' else 0,
                    'weather_rain': 1 if weather.condition == 'rain' else 0,
                    'weather_fog': 1 if weather.condition == 'fog' else 0,
                    'visibility_km': weather.visibility_km,
                    'wind_speed_kmh': weather.wind_speed_kmh,
                    'temperature_c': weather.temperature_c,
                    'weather_impact': weather.impact_factor
                })
            else:
                # Default weather features
                feature_row.update({
                    'weather_clear': 1,
                    'weather_rain': 0,
                    'weather_fog': 0,
                    'visibility_km': 10.0,
                    'wind_speed_kmh': 5.0,
                    'temperature_c': 25.0,
                    'weather_impact': 0.0
                })
            
            # Historical performance features
            if historical_metrics:
                recent_metrics = historical_metrics[-24:]  # Last 24 hours
                avg_delay = np.mean([m.average_delay_minutes for m in recent_metrics])
                avg_throughput = np.mean([m.throughput_trains_per_hour for m in recent_metrics])
                avg_utilization = np.mean([m.track_utilization for m in recent_metrics])
                
                feature_row.update({
                    'historical_avg_delay': avg_delay,
                    'historical_throughput': avg_throughput,
                    'historical_utilization': avg_utilization
                })
            else:
                feature_row.update({
                    'historical_avg_delay': 0.0,
                    'historical_throughput': 10.0,
                    'historical_utilization': 0.5
                })
            
            features.append(feature_row)
        
        df = pd.DataFrame(features)
        return df
    
    def train(self, training_data: List[Tuple[List[Train], float]], 
              weather_data: Optional[List[WeatherCondition]] = None,
              metrics_data: Optional[List[List[PerformanceMetrics]]] = None):
        """Train the delay prediction model."""
        X_list = []
        y_list = []
        
        for i, (trains, actual_delay) in enumerate(training_data):
            weather = weather_data[i] if weather_data else None
            metrics = metrics_data[i] if metrics_data else None
            
            features_df = self.prepare_features(trains, weather, metrics)
            
            # For multiple trains, use average features and max delay
            if len(features_df) > 1:
                feature_vector = features_df.mean().values
                target_delay = actual_delay
            else:
                feature_vector = features_df.iloc[0].values
                target_delay = actual_delay
            
            X_list.append(feature_vector)
            y_list.append(target_delay)
        
        X = np.array(X_list)
        y = np.array(y_list)
        
        # Store feature column names
        if len(training_data) > 0:
            sample_df = self.prepare_features(training_data[0][0])
            self.feature_columns = list(sample_df.columns)
        
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )
        
        # Scale features
        X_train_scaled = self.scaler.fit_transform(X_train)
        X_test_scaled = self.scaler.transform(X_test)
        
        # Train model
        self.model.fit(X_train_scaled, y_train)
        
        # Evaluate
        y_pred = self.model.predict(X_test_scaled)
        mae = mean_absolute_error(y_test, y_pred)
        
        logger.info(f"Delay prediction model trained. MAE: {mae:.2f} minutes")
        self.is_trained = True
        
        return mae
    
    def predict_delay(self, trains: List[Train], 
                     weather: Optional[WeatherCondition] = None,
                     historical_metrics: Optional[List[PerformanceMetrics]] = None) -> Dict[str, float]:
        """Predict delays for given trains."""
        if not self.is_trained:
            logger.warning("Model not trained. Returning default predictions.")
            return {train.id: 5.0 for train in trains}  # Default 5-minute delay
        
        features_df = self.prepare_features(trains, weather, historical_metrics)
        X = self.scaler.transform(features_df.values)
        
        predictions = self.model.predict(X)
        
        return {train.id: max(0, pred) for train, pred in zip(trains, predictions)}
    
    def get_feature_importance(self) -> Dict[str, float]:
        """Get feature importance scores."""
        if not self.is_trained:
            return {}
        
        importance_scores = self.model.feature_importances_
        return dict(zip(self.feature_columns, importance_scores))


class TrafficPatternAnalyzer:
    """
    Analyzes traffic patterns and predicts congestion.
    """
    
    def __init__(self):
        self.congestion_model = GradientBoostingClassifier(
            n_estimators=100,
            learning_rate=0.1,
            max_depth=6,
            random_state=42
        )
        self.scaler = StandardScaler()
        self.is_trained = False
    
    def analyze_hourly_patterns(self, historical_data: List[PerformanceMetrics]) -> Dict[int, float]:
        """Analyze traffic patterns by hour of day."""
        hourly_data = {}
        
        for metric in historical_data:
            hour = metric.timestamp.hour
            if hour not in hourly_data:
                hourly_data[hour] = []
            hourly_data[hour].append(metric.throughput_trains_per_hour)
        
        # Calculate average throughput by hour
        hourly_averages = {
            hour: np.mean(throughputs) 
            for hour, throughputs in hourly_data.items()
        }
        
        return hourly_averages
    
    def predict_congestion_level(self, current_trains: int, hour: int, 
                               day_of_week: int, weather_impact: float = 0.0) -> str:
        """Predict congestion level: 'low', 'medium', 'high'."""
        if not self.is_trained:
            # Simple heuristic if model not trained
            if current_trains > 15:
                return 'high'
            elif current_trains > 8:
                return 'medium'
            else:
                return 'low'
        
        features = np.array([[current_trains, hour, day_of_week, weather_impact]])
        features_scaled = self.scaler.transform(features)
        
        prediction = self.congestion_model.predict(features_scaled)[0]
        
        congestion_levels = ['low', 'medium', 'high']
        return congestion_levels[prediction]
    
    def train_congestion_model(self, training_data: List[Tuple[int, int, int, float, str]]):
        """Train the congestion prediction model."""
        X = []
        y = []
        
        label_encoder = LabelEncoder()
        
        for train_count, hour, day_of_week, weather_impact, congestion_level in training_data:
            X.append([train_count, hour, day_of_week, weather_impact])
            y.append(congestion_level)
        
        X = np.array(X)
        y_encoded = label_encoder.fit_transform(y)
        
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            X, y_encoded, test_size=0.2, random_state=42
        )
        
        # Scale features
        X_train_scaled = self.scaler.fit_transform(X_train)
        X_test_scaled = self.scaler.transform(X_test)
        
        # Train model
        self.congestion_model.fit(X_train_scaled, y_train)
        
        # Evaluate
        y_pred = self.congestion_model.predict(X_test_scaled)
        accuracy = accuracy_score(y_test, y_pred)
        
        logger.info(f"Congestion prediction model trained. Accuracy: {accuracy:.3f}")
        self.is_trained = True
        
        return accuracy


class PriorityOptimizer:
    """
    Optimizes train priorities dynamically based on multiple factors.
    """
    
    def __init__(self):
        self.weight_factors = {
            'base_priority': 0.4,
            'delay_factor': 0.25,
            'passenger_load': 0.15,
            'economic_impact': 0.1,
            'time_criticality': 0.1
        }
    
    def calculate_dynamic_priority(self, train: Train, 
                                 current_delay: float = 0,
                                 passenger_count: int = 0,
                                 economic_value: float = 1.0) -> float:
        """Calculate dynamic priority score for a train."""
        
        # Base priority (lower number = higher priority)
        base_score = (6 - train.priority.value) / 5.0  # Normalize to 0-1
        
        # Delay factor (higher delay = higher priority)
        delay_score = min(current_delay / 60.0, 1.0)  # Normalize to 0-1 (max 60 min)
        
        # Passenger load factor
        max_passengers = {
            TrainType.EXPRESS: 1000,
            TrainType.LOCAL: 1500,
            TrainType.FREIGHT: 0,
            TrainType.SPECIAL: 500,
            TrainType.MAINTENANCE: 0
        }
        
        max_pax = max_passengers.get(train.type, 500)
        passenger_score = (passenger_count / max_pax) if max_pax > 0 else 0
        
        # Economic impact factor
        economic_score = min(economic_value / 10.0, 1.0)  # Normalize
        
        # Time criticality (based on scheduled vs current time)
        now = datetime.now()
        time_diff = (train.scheduled_arrival - now).total_seconds() / 3600  # Hours
        time_score = max(0, 1 - abs(time_diff) / 4)  # 4-hour window
        
        # Calculate weighted score
        final_score = (
            self.weight_factors['base_priority'] * base_score +
            self.weight_factors['delay_factor'] * delay_score +
            self.weight_factors['passenger_load'] * passenger_score +
            self.weight_factors['economic_impact'] * economic_score +
            self.weight_factors['time_criticality'] * time_score
        )
        
        return min(max(final_score, 0.0), 1.0)  # Clamp to 0-1
    
    def reorder_trains_by_priority(self, trains: List[Train], 
                                  delays: Dict[str, float] = None,
                                  passenger_counts: Dict[str, int] = None) -> List[Train]:
        """Reorder trains based on dynamic priority calculation."""
        
        train_scores = []
        
        for train in trains:
            delay = delays.get(train.id, 0) if delays else 0
            passengers = passenger_counts.get(train.id, 0) if passenger_counts else 0
            
            priority_score = self.calculate_dynamic_priority(
                train, delay, passengers
            )
            
            train_scores.append((train, priority_score))
        
        # Sort by priority score (descending - higher score = higher priority)
        train_scores.sort(key=lambda x: x[1], reverse=True)
        
        return [train for train, score in train_scores]


class ModelManager:
    """
    Manages all ML models and provides unified interface.
    """
    
    def __init__(self):
        self.delay_predictor = DelayPredictionModel()
        self.traffic_analyzer = TrafficPatternAnalyzer()
        self.priority_optimizer = PriorityOptimizer()
        self.models_path = "models/saved_models/"
    
    def train_all_models(self, training_data: Dict):
        """Train all models with provided training data."""
        results = {}
        
        # Train delay prediction model
        if 'delay_data' in training_data:
            mae = self.delay_predictor.train(training_data['delay_data'])
            results['delay_model_mae'] = mae
        
        # Train congestion model
        if 'congestion_data' in training_data:
            accuracy = self.traffic_analyzer.train_congestion_model(
                training_data['congestion_data']
            )
            results['congestion_model_accuracy'] = accuracy
        
        return results
    
    def save_models(self):
        """Save trained models to disk."""
        import os
        os.makedirs(self.models_path, exist_ok=True)
        
        if self.delay_predictor.is_trained:
            joblib.dump(self.delay_predictor.model, 
                       f"{self.models_path}/delay_model.joblib")
            joblib.dump(self.delay_predictor.scaler, 
                       f"{self.models_path}/delay_scaler.joblib")
        
        if self.traffic_analyzer.is_trained:
            joblib.dump(self.traffic_analyzer.congestion_model, 
                       f"{self.models_path}/congestion_model.joblib")
            joblib.dump(self.traffic_analyzer.scaler, 
                       f"{self.models_path}/congestion_scaler.joblib")
    
    def load_models(self):
        """Load trained models from disk."""
        try:
            self.delay_predictor.model = joblib.load(
                f"{self.models_path}/delay_model.joblib"
            )
            self.delay_predictor.scaler = joblib.load(
                f"{self.models_path}/delay_scaler.joblib"
            )
            self.delay_predictor.is_trained = True
            
            self.traffic_analyzer.congestion_model = joblib.load(
                f"{self.models_path}/congestion_model.joblib"
            )
            self.traffic_analyzer.scaler = joblib.load(
                f"{self.models_path}/congestion_scaler.joblib"
            )
            self.traffic_analyzer.is_trained = True
            
            logger.info("Models loaded successfully")
        except FileNotFoundError:
            logger.warning("No saved models found. Using untrained models.")
    
    def get_comprehensive_recommendations(self, trains: List[Train], 
                                        weather: Optional[WeatherCondition] = None,
                                        historical_metrics: Optional[List[PerformanceMetrics]] = None) -> Dict:
        """Get comprehensive recommendations for train management."""
        
        # Predict delays
        delay_predictions = self.delay_predictor.predict_delay(
            trains, weather, historical_metrics
        )
        
        # Analyze congestion
        current_hour = datetime.now().hour
        current_dow = datetime.now().weekday()
        weather_impact = weather.impact_factor if weather else 0.0
        
        congestion_level = self.traffic_analyzer.predict_congestion_level(
            len(trains), current_hour, current_dow, weather_impact
        )
        
        # Optimize priorities
        optimized_trains = self.priority_optimizer.reorder_trains_by_priority(
            trains, delay_predictions
        )
        
        return {
            'delay_predictions': delay_predictions,
            'congestion_level': congestion_level,
            'optimized_train_order': [train.id for train in optimized_trains],
            'recommendations': self._generate_recommendations(
                trains, delay_predictions, congestion_level
            )
        }
    
    def _generate_recommendations(self, trains: List[Train], 
                                delay_predictions: Dict[str, float],
                                congestion_level: str) -> List[str]:
        """Generate actionable recommendations."""
        recommendations = []
        
        # High delay trains
        high_delay_trains = [
            train for train in trains 
            if delay_predictions.get(train.id, 0) > 15
        ]
        
        if high_delay_trains:
            recommendations.append(
                f"Consider rerouting {len(high_delay_trains)} trains with predicted delays >15min"
            )
        
        # Congestion recommendations
        if congestion_level == 'high':
            recommendations.append("High congestion predicted - implement holding strategies")
            recommendations.append("Consider using alternative routes for freight trains")
        elif congestion_level == 'medium':
            recommendations.append("Moderate congestion - monitor closely and prepare contingencies")
        
        # Priority recommendations
        critical_trains = [train for train in trains if train.priority == Priority.CRITICAL]
        if critical_trains:
            recommendations.append(f"Ensure clear path for {len(critical_trains)} critical trains")
        
        return recommendations