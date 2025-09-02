"""
Main FastAPI application for the train traffic control system.
"""
from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import List, Dict, Optional
from datetime import datetime, timedelta
import asyncio
import logging
from contextlib import asynccontextmanager

from data.models import (
    Train, Track, Station, OptimizationResult, Decision, 
    PerformanceMetrics, WeatherCondition, BusinessRules,
    TrainType, Priority, TrainStatus
)
from models.optimization_engine import TrainSchedulingOptimizer, ConflictResolver, NetworkAnalyzer
from models.ml_models import ModelManager
from app.decision_engine import DecisionSupportEngine
from app.data_manager import DataManager
from app.websocket_manager import WebSocketManager

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global instances
model_manager = ModelManager()
data_manager = DataManager()
websocket_manager = WebSocketManager()
decision_engine = DecisionSupportEngine(model_manager)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan management."""
    # Startup
    logger.info("Starting Train Traffic Control System...")
    
    # Load ML models
    model_manager.load_models()
    
    # Initialize data manager
    await data_manager.initialize()
    
    # Start background tasks
    asyncio.create_task(background_optimization_task())
    asyncio.create_task(performance_monitoring_task())
    
    yield
    
    # Shutdown
    logger.info("Shutting down Train Traffic Control System...")
    await data_manager.close()


app = FastAPI(
    title="AI-Powered Train Traffic Control System",
    description="Intelligent decision-support system for railway section controllers",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501", "http://127.0.0.1:8501"],  # Streamlit
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security
security = HTTPBearer()


def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Simple authentication - in production, implement proper JWT validation."""
    # For demo purposes, accept any token
    return {"user_id": "controller_1", "role": "section_controller"}


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "message": "AI-Powered Train Traffic Control System",
        "version": "1.0.0",
        "status": "operational",
        "timestamp": datetime.now().isoformat()
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "models_loaded": {
            "delay_predictor": model_manager.delay_predictor.is_trained,
            "traffic_analyzer": model_manager.traffic_analyzer.is_trained
        }
    }


# Train Management Endpoints

@app.get("/trains", response_model=List[Train])
async def get_trains(
    status: Optional[TrainStatus] = None,
    train_type: Optional[TrainType] = None,
    user = Depends(get_current_user)
):
    """Get list of trains with optional filtering."""
    trains = await data_manager.get_trains(status=status, train_type=train_type)
    return trains


@app.get("/trains/{train_id}", response_model=Train)
async def get_train(train_id: str, user = Depends(get_current_user)):
    """Get specific train details."""
    train = await data_manager.get_train(train_id)
    if not train:
        raise HTTPException(status_code=404, detail="Train not found")
    return train


@app.post("/trains", response_model=Train)
async def create_train(train: Train, user = Depends(get_current_user)):
    """Create a new train entry."""
    created_train = await data_manager.create_train(train)
    
    # Notify via WebSocket
    await websocket_manager.broadcast({
        "type": "train_created",
        "train": created_train.dict()
    })
    
    return created_train


@app.put("/trains/{train_id}", response_model=Train)
async def update_train(train_id: str, train_update: Train, user = Depends(get_current_user)):
    """Update train information."""
    updated_train = await data_manager.update_train(train_id, train_update)
    if not updated_train:
        raise HTTPException(status_code=404, detail="Train not found")
    
    # Notify via WebSocket
    await websocket_manager.broadcast({
        "type": "train_updated",
        "train": updated_train.dict()
    })
    
    return updated_train


# Optimization Endpoints

@app.post("/optimize/schedule", response_model=OptimizationResult)
async def optimize_schedule(
    section_id: str,
    time_horizon_hours: int = 4,
    user = Depends(get_current_user)
):
    """Optimize train schedule for a section."""
    try:
        # Get current trains, tracks, and stations
        trains = await data_manager.get_trains_in_section(section_id)
        tracks = await data_manager.get_tracks_in_section(section_id)
        stations = await data_manager.get_stations_in_section(section_id)
        business_rules = await data_manager.get_business_rules()
        
        # Run optimization
        optimizer = TrainSchedulingOptimizer(business_rules)
        result = optimizer.optimize_section_schedule(
            trains, tracks, stations, time_horizon_hours
        )
        
        # Store result
        await data_manager.store_optimization_result(result)
        
        # Notify via WebSocket
        await websocket_manager.broadcast({
            "type": "optimization_completed",
            "section_id": section_id,
            "result": result.dict()
        })
        
        return result
        
    except Exception as e:
        logger.error(f"Optimization failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Optimization failed: {str(e)}")


@app.get("/optimize/recommendations/{section_id}")
async def get_recommendations(
    section_id: str,
    user = Depends(get_current_user)
):
    """Get AI-powered recommendations for a section."""
    try:
        trains = await data_manager.get_trains_in_section(section_id)
        weather = await data_manager.get_current_weather(section_id)
        historical_metrics = await data_manager.get_historical_metrics(section_id, hours=24)
        
        recommendations = model_manager.get_comprehensive_recommendations(
            trains, weather, historical_metrics
        )
        
        return recommendations
        
    except Exception as e:
        logger.error(f"Failed to get recommendations: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get recommendations: {str(e)}")


# Decision Support Endpoints

@app.post("/decisions", response_model=Decision)
async def make_decision(
    train_id: str,
    action: str,
    reason: str,
    background_tasks: BackgroundTasks,
    user = Depends(get_current_user)
):
    """Record a traffic control decision."""
    try:
        train = await data_manager.get_train(train_id)
        if not train:
            raise HTTPException(status_code=404, detail="Train not found")
        
        # Get AI recommendation
        ai_recommendation = await decision_engine.get_recommendation(train)
        
        decision = Decision(
            controller_id=user["user_id"],
            train_id=train_id,
            action=action,
            reason=reason,
            expected_impact=ai_recommendation.get("expected_impact", "Unknown"),
            confidence_score=ai_recommendation.get("confidence", 0.5),
            is_ai_recommended=(action == ai_recommendation.get("recommended_action")),
            is_overridden=(action != ai_recommendation.get("recommended_action")),
            override_reason=reason if action != ai_recommendation.get("recommended_action") else None
        )
        
        # Store decision
        stored_decision = await data_manager.store_decision(decision)
        
        # Execute decision asynchronously
        background_tasks.add_task(execute_decision, stored_decision)
        
        return stored_decision
        
    except Exception as e:
        logger.error(f"Decision processing failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Decision processing failed: {str(e)}")


@app.get("/decisions")
async def get_decisions(
    train_id: Optional[str] = None,
    controller_id: Optional[str] = None,
    limit: int = 100,
    user = Depends(get_current_user)
):
    """Get decision history."""
    decisions = await data_manager.get_decisions(
        train_id=train_id,
        controller_id=controller_id,
        limit=limit
    )
    return decisions


# Simulation Endpoints

@app.post("/simulation/what-if")
async def run_what_if_simulation(
    scenario: Dict,
    user = Depends(get_current_user)
):
    """Run what-if simulation for different scenarios."""
    try:
        from simulation.scenario_simulator import ScenarioSimulator
        
        simulator = ScenarioSimulator()
        result = await simulator.run_scenario(scenario)
        
        return result
        
    except Exception as e:
        logger.error(f"Simulation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Simulation failed: {str(e)}")


# Performance Monitoring Endpoints

@app.get("/metrics/performance/{section_id}")
async def get_performance_metrics(
    section_id: str,
    hours: int = 24,
    user = Depends(get_current_user)
):
    """Get performance metrics for a section."""
    metrics = await data_manager.get_performance_metrics(section_id, hours)
    return metrics


@app.get("/metrics/kpi/{section_id}")
async def get_kpi_dashboard(
    section_id: str,
    user = Depends(get_current_user)
):
    """Get KPI dashboard data."""
    try:
        # Get current metrics
        current_metrics = await data_manager.get_current_metrics(section_id)
        
        # Get historical data for trends
        historical_metrics = await data_manager.get_historical_metrics(section_id, hours=168)  # 1 week
        
        # Calculate KPIs
        kpis = {
            "current_throughput": current_metrics.throughput_trains_per_hour if current_metrics else 0,
            "average_delay": current_metrics.average_delay_minutes if current_metrics else 0,
            "on_time_performance": current_metrics.on_time_performance if current_metrics else 0,
            "track_utilization": current_metrics.track_utilization if current_metrics else 0,
            "trends": {
                "throughput_trend": calculate_trend([m.throughput_trains_per_hour for m in historical_metrics]),
                "delay_trend": calculate_trend([m.average_delay_minutes for m in historical_metrics]),
                "otp_trend": calculate_trend([m.on_time_performance for m in historical_metrics])
            }
        }
        
        return kpis
        
    except Exception as e:
        logger.error(f"KPI calculation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"KPI calculation failed: {str(e)}")


# WebSocket endpoint
@app.websocket("/ws")
async def websocket_endpoint(websocket):
    """WebSocket endpoint for real-time updates."""
    await websocket_manager.connect(websocket)
    try:
        while True:
            # Keep connection alive and handle incoming messages
            data = await websocket.receive_text()
            # Echo back for now - implement specific message handling as needed
            await websocket.send_text(f"Echo: {data}")
    except Exception as e:
        logger.error(f"WebSocket error: {str(e)}")
    finally:
        websocket_manager.disconnect(websocket)


# Background Tasks

async def background_optimization_task():
    """Background task for continuous optimization."""
    while True:
        try:
            # Run optimization for all active sections every 5 minutes
            sections = await data_manager.get_active_sections()
            
            for section in sections:
                trains = await data_manager.get_trains_in_section(section.id)
                if len(trains) > 1:  # Only optimize if multiple trains
                    tracks = await data_manager.get_tracks_in_section(section.id)
                    stations = await data_manager.get_stations_in_section(section.id)
                    business_rules = await data_manager.get_business_rules()
                    
                    optimizer = TrainSchedulingOptimizer(business_rules)
                    result = optimizer.optimize_section_schedule(trains, tracks, stations)
                    
                    await data_manager.store_optimization_result(result)
                    
                    # Broadcast update
                    await websocket_manager.broadcast({
                        "type": "background_optimization",
                        "section_id": section.id,
                        "timestamp": datetime.now().isoformat()
                    })
            
            await asyncio.sleep(300)  # 5 minutes
            
        except Exception as e:
            logger.error(f"Background optimization error: {str(e)}")
            await asyncio.sleep(60)  # Wait 1 minute before retry


async def performance_monitoring_task():
    """Background task for performance monitoring."""
    while True:
        try:
            sections = await data_manager.get_active_sections()
            
            for section in sections:
                # Calculate current performance metrics
                trains = await data_manager.get_trains_in_section(section.id)
                
                if trains:
                    # Calculate metrics
                    completed_trains = [t for t in trains if t.status == TrainStatus.COMPLETED]
                    delayed_trains = [t for t in trains if t.delay_minutes > 5]
                    
                    metrics = PerformanceMetrics(
                        section_id=section.id,
                        throughput_trains_per_hour=len(completed_trains) / 1.0,  # Last hour
                        average_delay_minutes=sum(t.delay_minutes for t in trains) / len(trains),
                        on_time_performance=1.0 - (len(delayed_trains) / len(trains)),
                        track_utilization=min(len(trains) / 20.0, 1.0),  # Assume max 20 trains
                        conflicts_resolved=0,  # Would be calculated from actual conflicts
                        average_resolution_time=0.0
                    )
                    
                    await data_manager.store_performance_metrics(metrics)
            
            await asyncio.sleep(3600)  # 1 hour
            
        except Exception as e:
            logger.error(f"Performance monitoring error: {str(e)}")
            await asyncio.sleep(300)  # Wait 5 minutes before retry


async def execute_decision(decision: Decision):
    """Execute a traffic control decision."""
    try:
        train = await data_manager.get_train(decision.train_id)
        if not train:
            return
        
        # Execute the decision based on action
        if decision.action == "proceed":
            train.status = TrainStatus.RUNNING
        elif decision.action == "hold":
            train.status = TrainStatus.HELD
        elif decision.action == "reroute":
            # Implement rerouting logic
            pass
        elif decision.action == "priority_change":
            # Implement priority change logic
            pass
        
        # Update train status
        await data_manager.update_train(decision.train_id, train)
        
        # Broadcast decision execution
        await websocket_manager.broadcast({
            "type": "decision_executed",
            "decision_id": decision.id,
            "train_id": decision.train_id,
            "action": decision.action
        })
        
    except Exception as e:
        logger.error(f"Decision execution failed: {str(e)}")


def calculate_trend(values: List[float]) -> str:
    """Calculate trend direction from a list of values."""
    if len(values) < 2:
        return "stable"
    
    recent_avg = sum(values[-3:]) / len(values[-3:])
    older_avg = sum(values[:3]) / len(values[:3])
    
    if recent_avg > older_avg * 1.05:
        return "increasing"
    elif recent_avg < older_avg * 0.95:
        return "decreasing"
    else:
        return "stable"


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)