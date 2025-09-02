"""
WebSocket manager for real-time communication.
"""
import json
import asyncio
from typing import List, Dict, Any
from fastapi import WebSocket
import logging

logger = logging.getLogger(__name__)


class WebSocketManager:
    """
    Manages WebSocket connections for real-time updates.
    """
    
    def __init__(self):
        self.active_connections: List[WebSocket] = []
        self.connection_info: Dict[WebSocket, Dict[str, Any]] = {}
    
    async def connect(self, websocket: WebSocket, user_id: str = None, section_id: str = None):
        """Accept a WebSocket connection."""
        await websocket.accept()
        self.active_connections.append(websocket)
        
        # Store connection metadata
        self.connection_info[websocket] = {
            "user_id": user_id,
            "section_id": section_id,
            "connected_at": asyncio.get_event_loop().time()
        }
        
        logger.info(f"WebSocket connected. Total connections: {len(self.active_connections)}")
        
        # Send welcome message
        await self.send_personal_message({
            "type": "connection_established",
            "message": "Connected to Train Traffic Control System",
            "timestamp": asyncio.get_event_loop().time()
        }, websocket)
    
    def disconnect(self, websocket: WebSocket):
        """Remove a WebSocket connection."""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        
        if websocket in self.connection_info:
            del self.connection_info[websocket]
        
        logger.info(f"WebSocket disconnected. Total connections: {len(self.active_connections)}")
    
    async def send_personal_message(self, message: Dict[str, Any], websocket: WebSocket):
        """Send a message to a specific WebSocket connection."""
        try:
            await websocket.send_text(json.dumps(message))
        except Exception as e:
            logger.error(f"Error sending personal message: {str(e)}")
            self.disconnect(websocket)
    
    async def broadcast(self, message: Dict[str, Any], section_filter: str = None):
        """Broadcast a message to all connected clients or filtered by section."""
        if not self.active_connections:
            return
        
        # Add timestamp to message
        message["broadcast_timestamp"] = asyncio.get_event_loop().time()
        
        # Filter connections if section_filter is provided
        target_connections = []
        if section_filter:
            target_connections = [
                ws for ws in self.active_connections 
                if self.connection_info.get(ws, {}).get("section_id") == section_filter
            ]
        else:
            target_connections = self.active_connections.copy()
        
        # Send to all target connections
        disconnected_connections = []
        for connection in target_connections:
            try:
                await connection.send_text(json.dumps(message))
            except Exception as e:
                logger.error(f"Error broadcasting to connection: {str(e)}")
                disconnected_connections.append(connection)
        
        # Clean up disconnected connections
        for connection in disconnected_connections:
            self.disconnect(connection)
        
        logger.info(f"Broadcasted message to {len(target_connections)} connections")
    
    async def send_train_update(self, train_data: Dict[str, Any], section_id: str = None):
        """Send train update to relevant connections."""
        message = {
            "type": "train_update",
            "data": train_data
        }
        await self.broadcast(message, section_filter=section_id)
    
    async def send_optimization_result(self, result_data: Dict[str, Any], section_id: str = None):
        """Send optimization result to relevant connections."""
        message = {
            "type": "optimization_result",
            "data": result_data
        }
        await self.broadcast(message, section_filter=section_id)
    
    async def send_alert(self, alert_type: str, alert_message: str, 
                        severity: str = "info", section_id: str = None):
        """Send alert to relevant connections."""
        message = {
            "type": "alert",
            "alert_type": alert_type,
            "message": alert_message,
            "severity": severity,
            "timestamp": asyncio.get_event_loop().time()
        }
        await self.broadcast(message, section_filter=section_id)
    
    async def send_performance_update(self, metrics_data: Dict[str, Any], section_id: str = None):
        """Send performance metrics update."""
        message = {
            "type": "performance_update",
            "data": metrics_data
        }
        await self.broadcast(message, section_filter=section_id)
    
    async def send_decision_notification(self, decision_data: Dict[str, Any], section_id: str = None):
        """Send decision notification to relevant connections."""
        message = {
            "type": "decision_made",
            "data": decision_data
        }
        await self.broadcast(message, section_filter=section_id)
    
    def get_connection_stats(self) -> Dict[str, Any]:
        """Get statistics about current connections."""
        total_connections = len(self.active_connections)
        
        # Group by section
        section_counts = {}
        user_counts = {}
        
        for ws, info in self.connection_info.items():
            section_id = info.get("section_id", "unknown")
            user_id = info.get("user_id", "anonymous")
            
            section_counts[section_id] = section_counts.get(section_id, 0) + 1
            user_counts[user_id] = user_counts.get(user_id, 0) + 1
        
        return {
            "total_connections": total_connections,
            "connections_by_section": section_counts,
            "connections_by_user": user_counts,
            "active_since": min([info.get("connected_at", 0) for info in self.connection_info.values()] or [0])
        }
    
    async def ping_all_connections(self):
        """Send ping to all connections to check connectivity."""
        ping_message = {
            "type": "ping",
            "timestamp": asyncio.get_event_loop().time()
        }
        await self.broadcast(ping_message)
    
    async def handle_client_message(self, websocket: WebSocket, message: str):
        """Handle incoming message from client."""
        try:
            data = json.loads(message)
            message_type = data.get("type")
            
            if message_type == "pong":
                # Handle pong response
                logger.debug("Received pong from client")
            
            elif message_type == "subscribe_section":
                # Update connection info with section subscription
                section_id = data.get("section_id")
                if websocket in self.connection_info:
                    self.connection_info[websocket]["section_id"] = section_id
                
                await self.send_personal_message({
                    "type": "subscription_confirmed",
                    "section_id": section_id
                }, websocket)
            
            elif message_type == "unsubscribe_section":
                # Remove section subscription
                if websocket in self.connection_info:
                    self.connection_info[websocket]["section_id"] = None
                
                await self.send_personal_message({
                    "type": "unsubscription_confirmed"
                }, websocket)
            
            elif message_type == "request_status":
                # Send current system status
                stats = self.get_connection_stats()
                await self.send_personal_message({
                    "type": "system_status",
                    "data": stats
                }, websocket)
            
            else:
                logger.warning(f"Unknown message type: {message_type}")
        
        except json.JSONDecodeError:
            logger.error("Invalid JSON received from client")
            await self.send_personal_message({
                "type": "error",
                "message": "Invalid JSON format"
            }, websocket)
        
        except Exception as e:
            logger.error(f"Error handling client message: {str(e)}")
            await self.send_personal_message({
                "type": "error",
                "message": "Internal server error"
            }, websocket)