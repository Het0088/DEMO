"""
Decision support engine for train traffic control.
"""
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import numpy as np
from data.models import Train, TrainStatus, Priority, TrainType
from models.ml_models import ModelManager


class DecisionSupportEngine:
    """
    Core decision support engine that provides AI-powered recommendations.
    """
    
    def __init__(self, model_manager: ModelManager):
        self.model_manager = model_manager
        self.decision_rules = {
            'safety_buffer_minutes': 3,
            'max_holding_time': 30,
            'priority_override_threshold': 0.8,
            'delay_threshold_critical': 15,
            'delay_threshold_warning': 5
        }
    
    async def get_recommendation(self, train: Train, 
                               context_trains: Optional[List[Train]] = None,
                               weather_conditions: Optional[Any] = None) -> Dict[str, Any]:
        """
        Get AI-powered recommendation for a specific train.
        """
        try:
            # Analyze current situation
            situation_analysis = self._analyze_situation(train, context_trains)
            
            # Get ML predictions
            ml_predictions = self._get_ml_predictions(train, context_trains, weather_conditions)
            
            # Apply decision rules
            recommendation = self._apply_decision_rules(
                train, situation_analysis, ml_predictions
            )
            
            # Calculate confidence score
            confidence = self._calculate_confidence(
                train, situation_analysis, ml_predictions
            )
            
            return {
                'recommended_action': recommendation['action'],
                'reason': recommendation['reason'],
                'expected_impact': recommendation['impact'],
                'confidence': confidence,
                'alternatives': recommendation.get('alternatives', []),
                'risk_assessment': self._assess_risks(train, recommendation),
                'ml_insights': ml_predictions
            }
            
        except Exception as e:
            # Fallback recommendation
            return {
                'recommended_action': 'hold',
                'reason': f'Error in analysis: {str(e)}. Recommending safe default.',
                'expected_impact': 'Minimal delay increase',
                'confidence': 0.3,
                'alternatives': ['proceed_with_caution'],
                'risk_assessment': {'level': 'medium', 'factors': ['analysis_error']},
                'ml_insights': {}
            }
    
    def _analyze_situation(self, train: Train, 
                          context_trains: Optional[List[Train]] = None) -> Dict[str, Any]:
        """Analyze the current traffic situation."""
        analysis = {
            'train_status': train.status.value,
            'current_delay': train.delay_minutes,
            'priority_level': train.priority.value,
            'train_type': train.type.value,
            'is_critical': train.priority == Priority.CRITICAL,
            'is_severely_delayed': train.delay_minutes > self.decision_rules['delay_threshold_critical']
        }
        
        if context_trains:
            # Analyze conflicts with other trains
            conflicts = self._detect_conflicts(train, context_trains)
            analysis.update({
                'conflict_count': len(conflicts),
                'has_priority_conflicts': any(
                    c['other_train_priority'] <= train.priority.value for c in conflicts
                ),
                'nearby_trains': len([
                    t for t in context_trains 
                    if t.current_station == train.current_station and t.id != train.id
                ]),
                'conflicts': conflicts
            })
        else:
            analysis.update({
                'conflict_count': 0,
                'has_priority_conflicts': False,
                'nearby_trains': 0,
                'conflicts': []
            })
        
        return analysis
    
    def _detect_conflicts(self, train: Train, other_trains: List[Train]) -> List[Dict[str, Any]]:
        """Detect potential conflicts with other trains."""
        conflicts = []
        
        for other_train in other_trains:
            if other_train.id == train.id:
                continue
            
            # Time-based conflict detection
            time_diff = abs(
                (train.scheduled_arrival - other_train.scheduled_arrival).total_seconds() / 60
            )
            
            # Location-based conflict detection
            same_location = (
                train.current_station == other_train.current_station or
                train.destination_station == other_train.destination_station
            )
            
            if time_diff < self.decision_rules['safety_buffer_minutes'] and same_location:
                conflicts.append({
                    'other_train_id': other_train.id,
                    'other_train_priority': other_train.priority.value,
                    'time_difference_minutes': time_diff,
                    'conflict_type': 'time_location',
                    'severity': 'high' if time_diff < 1 else 'medium'
                })
        
        return conflicts
    
    def _get_ml_predictions(self, train: Train, 
                           context_trains: Optional[List[Train]] = None,
                           weather_conditions: Optional[Any] = None) -> Dict[str, Any]:
        """Get ML model predictions."""
        predictions = {}
        
        try:
            # Delay prediction
            if context_trains:
                delay_preds = self.model_manager.delay_predictor.predict_delay(
                    [train] + context_trains, weather_conditions
                )
                predictions['predicted_delay'] = delay_preds.get(train.id, 0)
            else:
                predictions['predicted_delay'] = train.delay_minutes
            
            # Traffic analysis
            current_hour = datetime.now().hour
            current_dow = datetime.now().weekday()
            weather_impact = weather_conditions.impact_factor if weather_conditions else 0.0
            
            train_count = len(context_trains) if context_trains else 1
            congestion_level = self.model_manager.traffic_analyzer.predict_congestion_level(
                train_count, current_hour, current_dow, weather_impact
            )
            predictions['congestion_level'] = congestion_level
            
            # Priority optimization
            if context_trains:
                optimized_order = self.model_manager.priority_optimizer.reorder_trains_by_priority(
                    [train] + context_trains
                )
                train_position = next(
                    (i for i, t in enumerate(optimized_order) if t.id == train.id), 
                    0
                )
                predictions['recommended_position'] = train_position
            else:
                predictions['recommended_position'] = 0
            
        except Exception as e:
            predictions['error'] = str(e)
        
        return predictions
    
    def _apply_decision_rules(self, train: Train, 
                            situation: Dict[str, Any],
                            ml_predictions: Dict[str, Any]) -> Dict[str, Any]:
        """Apply business rules to determine recommendation."""
        
        # Critical train handling
        if situation['is_critical']:
            return {
                'action': 'proceed',
                'reason': 'Critical priority train - clear path immediately',
                'impact': 'Minimal delay, high priority fulfilled',
                'alternatives': ['expedite']
            }
        
        # Severe delay handling
        if situation['is_severely_delayed']:
            if situation['conflict_count'] == 0:
                return {
                    'action': 'proceed',
                    'reason': 'Severely delayed train with no conflicts - proceed to recover time',
                    'impact': 'Delay recovery, improved OTP',
                    'alternatives': ['expedite', 'reroute']
                }
            else:
                return {
                    'action': 'reroute',
                    'reason': 'Severely delayed train with conflicts - find alternative path',
                    'impact': 'Potential delay increase but conflict avoidance',
                    'alternatives': ['hold', 'priority_boost']
                }
        
        # High congestion handling
        congestion = ml_predictions.get('congestion_level', 'low')
        if congestion == 'high':
            if train.type == TrainType.FREIGHT:
                return {
                    'action': 'hold',
                    'reason': 'High congestion - hold freight train for passenger priority',
                    'impact': 'Improved passenger service, freight delay',
                    'alternatives': ['reroute', 'reschedule']
                }
            elif train.priority.value <= 2:  # High priority
                return {
                    'action': 'proceed',
                    'reason': 'High priority train in congestion - maintain schedule',
                    'impact': 'Schedule adherence, potential congestion increase',
                    'alternatives': ['expedite']
                }
        
        # Conflict resolution
        if situation['has_priority_conflicts']:
            return {
                'action': 'hold',
                'reason': 'Priority conflict detected - hold for higher priority train',
                'impact': 'Minor delay, priority order maintained',
                'alternatives': ['negotiate_crossing', 'reroute']
            }
        
        # Default recommendation based on current status
        if train.status == TrainStatus.HELD:
            predicted_delay = ml_predictions.get('predicted_delay', 0)
            if predicted_delay < self.decision_rules['delay_threshold_warning']:
                return {
                    'action': 'proceed',
                    'reason': 'Low predicted delay - safe to proceed',
                    'impact': 'Schedule recovery, improved throughput',
                    'alternatives': ['monitor']
                }
            else:
                return {
                    'action': 'hold',
                    'reason': 'High predicted delay - continue holding',
                    'impact': 'Delay containment, system stability',
                    'alternatives': ['reroute', 'reschedule']
                }
        
        # Normal operation
        return {
            'action': 'proceed',
            'reason': 'Normal conditions - proceed as scheduled',
            'impact': 'Schedule adherence, optimal throughput',
            'alternatives': ['monitor']
        }
    
    def _calculate_confidence(self, train: Train, 
                            situation: Dict[str, Any],
                            ml_predictions: Dict[str, Any]) -> float:
        """Calculate confidence score for the recommendation."""
        base_confidence = 0.7
        
        # Adjust based on data quality
        if 'error' in ml_predictions:
            base_confidence *= 0.5
        
        # Adjust based on situation complexity
        if situation['conflict_count'] > 3:
            base_confidence *= 0.8
        
        # Adjust based on train criticality
        if situation['is_critical']:
            base_confidence *= 1.2  # More confident about critical trains
        
        # Adjust based on delay severity
        if situation['current_delay'] > 30:
            base_confidence *= 0.9  # Less confident with severe delays
        
        # Ensure confidence is within bounds
        return max(0.1, min(1.0, base_confidence))
    
    def _assess_risks(self, train: Train, recommendation: Dict[str, Any]) -> Dict[str, Any]:
        """Assess risks associated with the recommendation."""
        risks = {
            'level': 'low',
            'factors': []
        }
        
        action = recommendation['action']
        
        if action == 'proceed':
            if train.delay_minutes > 10:
                risks['factors'].append('proceeding_with_existing_delay')
                risks['level'] = 'medium'
            
        elif action == 'hold':
            if train.priority.value <= 2:  # High priority
                risks['factors'].append('holding_high_priority_train')
                risks['level'] = 'medium'
            
            if train.delay_minutes > 20:
                risks['factors'].append('additional_delay_on_already_delayed_train')
                risks['level'] = 'high'
        
        elif action == 'reroute':
            risks['factors'].append('route_change_complexity')
            risks['factors'].append('potential_additional_delay')
            risks['level'] = 'medium'
        
        return risks
    
    def get_section_recommendations(self, section_trains: List[Train],
                                  weather_conditions: Optional[Any] = None) -> Dict[str, Any]:
        """Get comprehensive recommendations for an entire section."""
        
        # Analyze overall section status
        total_trains = len(section_trains)
        delayed_trains = [t for t in section_trains if t.delay_minutes > 5]
        critical_trains = [t for t in section_trains if t.priority == Priority.CRITICAL]
        
        # Get ML insights
        ml_recommendations = self.model_manager.get_comprehensive_recommendations(
            section_trains, weather_conditions
        )
        
        # Generate section-level recommendations
        section_recommendations = []
        
        if len(delayed_trains) / total_trains > 0.3:  # >30% trains delayed
            section_recommendations.append({
                'type': 'operational',
                'priority': 'high',
                'message': f'{len(delayed_trains)} of {total_trains} trains are delayed. Consider system-wide intervention.',
                'actions': ['implement_holding_strategy', 'activate_alternative_routes']
            })
        
        if critical_trains:
            section_recommendations.append({
                'type': 'priority',
                'priority': 'critical',
                'message': f'{len(critical_trains)} critical trains in section. Ensure clear priority.',
                'actions': ['clear_priority_path', 'expedite_processing']
            })
        
        congestion_level = ml_recommendations.get('congestion_level', 'low')
        if congestion_level == 'high':
            section_recommendations.append({
                'type': 'capacity',
                'priority': 'high',
                'message': 'High congestion predicted. Implement traffic management measures.',
                'actions': ['stagger_departures', 'use_crossover_facilities', 'coordinate_with_adjacent_sections']
            })
        
        return {
            'section_summary': {
                'total_trains': total_trains,
                'delayed_trains': len(delayed_trains),
                'critical_trains': len(critical_trains),
                'average_delay': sum(t.delay_minutes for t in section_trains) / total_trains if total_trains > 0 else 0,
                'congestion_level': congestion_level
            },
            'recommendations': section_recommendations,
            'ml_insights': ml_recommendations,
            'train_priorities': ml_recommendations.get('optimized_train_order', [])
        }