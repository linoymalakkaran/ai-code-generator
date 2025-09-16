"""
Concurrent Connection Manager for handling multiple concurrent WebSocket connections.
"""
import sys
import os
import json
import uuid
import asyncio
import logging
from typing import Dict, Set, Optional, List, Any
from fastapi import WebSocket
from datetime import datetime, timedelta

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from models.message import Message, MessageType

logger = logging.getLogger(__name__)


class ConcurrentConnectionManager:
    """Manages WebSocket connections with support for multiple concurrent users per session."""
    
    def __init__(self):
        # session_id -> {user_id -> {connection_id -> websocket}}
        self.active_connections: Dict[str, Dict[str, Dict[str, WebSocket]]] = {}
        
        # Track active AI tasks per session and user
        self.active_tasks: Dict[str, Set[str]] = {}  # session_id -> {task_ids}
        self.user_tasks: Dict[str, Set[str]] = {}  # user_id -> {task_ids}
        
        # Connection metadata
        self.connection_metadata: Dict[str, Dict[str, Any]] = {}  # connection_id -> metadata
        
        # Rate limiting
        self.user_message_counts: Dict[str, List[datetime]] = {}  # user_id -> [timestamps]
        self.session_message_counts: Dict[str, List[datetime]] = {}  # session_id -> [timestamps]
        
        # Cleanup task
        self._cleanup_task = None
        self._start_cleanup_task()
        
        # Redis subscriber for responses from Celery workers
        self._redis_subscriber_task = None
        # Note: Redis subscriber will be started when first WebSocket connection is made
    
    async def connect_user(
        self, 
        websocket: WebSocket, 
        session_id: str, 
        user_id: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Connect user to session with proper isolation.
        
        Args:
            websocket: WebSocket connection
            session_id: Session identifier
            user_id: User identifier
            metadata: Additional connection metadata
            
        Returns:
            Connection ID for tracking
        """
        try:
            # Ensure cleanup task is running
            self._ensure_cleanup_task()
            # Ensure Redis subscriber is running
            self._ensure_redis_subscriber()
            connection_id = str(uuid.uuid4())
            
            # Initialize session structure if needed
            if session_id not in self.active_connections:
                self.active_connections[session_id] = {}
            if user_id not in self.active_connections[session_id]:
                self.active_connections[session_id][user_id] = {}
            
            # Add connection
            self.active_connections[session_id][user_id][connection_id] = websocket
            
            # Store connection metadata
            self.connection_metadata[connection_id] = {
                'session_id': session_id,
                'user_id': user_id,
                'connected_at': datetime.utcnow(),
                'last_activity': datetime.utcnow(),
                'metadata': metadata or {}
            }
            
            # Initialize task tracking
            if session_id not in self.active_tasks:
                self.active_tasks[session_id] = set()
            if user_id not in self.user_tasks:
                self.user_tasks[user_id] = set()
            
            # Initialize rate limiting
            if user_id not in self.user_message_counts:
                self.user_message_counts[user_id] = []
            if session_id not in self.session_message_counts:
                self.session_message_counts[session_id] = []
            
            logger.info(f"User {user_id} connected to session {session_id} with connection {connection_id}")
            logger.info(f"Session {session_id} now has {self.get_session_user_count(session_id)} users")
            
            return connection_id
            
        except Exception as e:
            logger.error(f"Error connecting user {user_id} to session {session_id}: {e}")
            raise
    
    def disconnect_user(self, session_id: str, user_id: str, connection_id: str):
        """Disconnect specific user connection from session."""
        try:
            if (session_id in self.active_connections and 
                user_id in self.active_connections[session_id] and
                connection_id in self.active_connections[session_id][user_id]):
                
                # Remove connection
                del self.active_connections[session_id][user_id][connection_id]
                
                # Remove connection metadata
                if connection_id in self.connection_metadata:
                    del self.connection_metadata[connection_id]
                
                # Clean up empty user connections
                if not self.active_connections[session_id][user_id]:
                    del self.active_connections[session_id][user_id]
                
                # Clean up empty session
                if not self.active_connections[session_id]:
                    del self.active_connections[session_id]
                    if session_id in self.active_tasks:
                        del self.active_tasks[session_id]
                    if session_id in self.session_message_counts:
                        del self.session_message_counts[session_id]
                
                logger.info(f"User {user_id} disconnected from session {session_id} (connection {connection_id})")
                logger.info(f"Session {session_id} now has {self.get_session_user_count(session_id)} users")
                
        except Exception as e:
            logger.error(f"Error disconnecting user {user_id} from session {session_id}: {e}")
    
    async def send_to_user(
        self, 
        session_id: str, 
        user_id: str, 
        message: Dict[str, Any],
        exclude_connection: Optional[str] = None
    ) -> bool:
        """
        Send message to specific user in session.
        
        Args:
            session_id: Session identifier
            user_id: User identifier
            message: Message to send
            exclude_connection: Connection ID to exclude from sending
            
        Returns:
            True if message was sent successfully to at least one connection
        """
        try:
            if session_id not in self.active_connections:
                logger.warning(f"Session {session_id} not found in active connections")
                return False
            
            if user_id not in self.active_connections[session_id]:
                logger.warning(f"User {user_id} not found in session {session_id}")
                return False
            
            user_connections = self.active_connections[session_id][user_id]
            if not isinstance(user_connections, dict):
                logger.error(f"Invalid user connections structure for user {user_id} in session {session_id}: {type(user_connections)}")
                return False
            
            successful_sends = 0
            failed_connections = []
            
            # Create a copy of connection IDs to avoid modification during iteration
            connection_ids = list(user_connections.keys())
            
            for connection_id in connection_ids:
                # Validate connection_id is a string
                if not isinstance(connection_id, str):
                    logger.error(f"Invalid connection_id type: {type(connection_id)}, value: {connection_id}")
                    continue
                
                # Skip excluded connection
                if exclude_connection and connection_id == exclude_connection:
                    continue
                
                websocket = user_connections.get(connection_id)
                if not websocket:
                    logger.warning(f"WebSocket not found for connection {connection_id}")
                    continue
                
                try:
                    await websocket.send_text(json.dumps(message))
                    successful_sends += 1
                    
                    # Update last activity
                    if connection_id in self.connection_metadata:
                        self.connection_metadata[connection_id]['last_activity'] = datetime.utcnow()
                        
                except Exception as e:
                    logger.error(f"Error sending message to user {user_id} connection {connection_id}: {e}")
                    failed_connections.append(connection_id)
            
            # Remove failed connections
            for connection_id in failed_connections:
                self.disconnect_user(session_id, user_id, connection_id)
            
            return successful_sends > 0
            
        except Exception as e:
            logger.error(f"Error sending message to user {user_id} in session {session_id}: {e}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
            return False
    
    async def send_to_session(
        self, 
        session_id: str, 
        message: Dict[str, Any],
        exclude_user: Optional[str] = None,
        exclude_connection: Optional[str] = None
    ) -> int:
        """
        Broadcast message to all users in session.
        
        Args:
            session_id: Session identifier
            message: Message to broadcast
            exclude_user: User ID to exclude from broadcast
            exclude_connection: Connection ID to exclude from broadcast
            
        Returns:
            Number of users the message was sent to
        """
        try:
            if session_id not in self.active_connections:
                logger.warning(f"Session {session_id} not found in active connections")
                return 0
            
            session_connections = self.active_connections[session_id]
            if not isinstance(session_connections, dict):
                logger.error(f"Invalid session connections structure for {session_id}: {type(session_connections)}")
                return 0
            
            successful_users = 0
            
            # Create a copy of user IDs to avoid modification during iteration
            user_ids = list(session_connections.keys())
            
            for user_id in user_ids:
                # Validate user_id is a string
                if not isinstance(user_id, str):
                    logger.error(f"Invalid user_id type: {type(user_id)}, value: {user_id}")
                    continue
                
                # Skip excluded user
                if exclude_user and user_id == exclude_user:
                    continue
                
                success = await self.send_to_user(
                    session_id, user_id, message, exclude_connection
                )
                if success:
                    successful_users += 1
            
            return successful_users
            
        except Exception as e:
            logger.error(f"Error broadcasting message to session {session_id}: {e}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
            return 0
    
    async def send_to_all_sessions(self, message: Dict[str, Any]) -> int:
        """Broadcast message to all active sessions."""
        try:
            total_sessions = 0
            
            for session_id in self.active_connections:
                users_sent = await self.send_to_session(session_id, message)
                if users_sent > 0:
                    total_sessions += 1
            
            return total_sessions
            
        except Exception as e:
            logger.error(f"Error broadcasting message to all sessions: {e}")
            return 0
    
    def add_user_task(self, session_id: str, user_id: str, task_id: str):
        """Track active task for user and session."""
        try:
            if session_id not in self.active_tasks:
                self.active_tasks[session_id] = set()
            if user_id not in self.user_tasks:
                self.user_tasks[user_id] = set()
            
            self.active_tasks[session_id].add(task_id)
            self.user_tasks[user_id].add(task_id)
            
            logger.info(f"Added task {task_id} for user {user_id} in session {session_id}")
            
        except Exception as e:
            logger.error(f"Error adding task {task_id} for user {user_id}: {e}")
    
    def remove_user_task(self, session_id: str, user_id: str, task_id: str):
        """Remove completed task from tracking."""
        try:
            if session_id in self.active_tasks:
                self.active_tasks[session_id].discard(task_id)
            if user_id in self.user_tasks:
                self.user_tasks[user_id].discard(task_id)
            
            logger.info(f"Removed task {task_id} for user {user_id} in session {session_id}")
            
        except Exception as e:
            logger.error(f"Error removing task {task_id} for user {user_id}: {e}")
    
    def is_user_busy(self, user_id: str) -> bool:
        """Check if user has active tasks."""
        return len(self.user_tasks.get(user_id, set())) > 0
    
    def is_session_busy(self, session_id: str) -> bool:
        """Check if session has active tasks."""
        return len(self.active_tasks.get(session_id, set())) > 0
    
    def set_session_busy(self, session_id: str, busy: bool):
        """Set the busy state for a session."""
        # For concurrent manager, we track busy state through active tasks
        # This method is kept for compatibility with sync version
        pass
    
    async def send_message(self, message: dict, session_id: str, exclude_connection: str = None) -> bool:
        """Send message to all connections for a session, optionally excluding one."""
        if session_id not in self.active_connections:
            return False
        
        successful_sends = 0
        failed_connections = []
        
        # Send to all users in the session
        for user_id, user_connections in self.active_connections[session_id].items():
            for connection_id, websocket in user_connections.items():
                # Skip excluded connection
                if exclude_connection and connection_id == exclude_connection:
                    continue
                    
                try:
                    await websocket.send_text(json.dumps(message))
                    successful_sends += 1
                except Exception as e:
                    logger.error(f"Error sending message to {session_id}:{user_id}:{connection_id}: {e}")
                    failed_connections.append((user_id, connection_id))
        
        # Remove failed connections
        for user_id, connection_id in failed_connections:
            await self.disconnect_user(session_id, user_id, connection_id)
        
        logger.info(f"Sent message to {successful_sends} connections for session {session_id}")
        return successful_sends > 0
    
    async def broadcast_to_session(self, message: dict, session_id: str, sender_connection: str = None) -> bool:
        """Broadcast a message to all tabs in a session except the sender."""
        return await self.send_message(message, session_id, exclude_connection=sender_connection)
    
    def get_user_task_count(self, user_id: str) -> int:
        """Get number of active tasks for user."""
        return len(self.user_tasks.get(user_id, set()))
    
    def get_session_connection_count(self, session_id: str) -> int:
        """Get number of active connections for a session."""
        if session_id not in self.active_connections:
            return 0
        
        total_connections = 0
        for user_connections in self.active_connections[session_id].values():
            total_connections += len(user_connections)
        return total_connections
    
    def get_session_task_count(self, session_id: str) -> int:
        """Get number of active tasks for session."""
        return len(self.active_tasks.get(session_id, set()))
    
    def get_session_user_count(self, session_id: str) -> int:
        """Get number of users in session."""
        if session_id not in self.active_connections:
            return 0
        return len(self.active_connections[session_id])
    
    def get_session_connection_count(self, session_id: str) -> int:
        """Get total number of connections in session."""
        if session_id not in self.active_connections:
            return 0
        
        total_connections = 0
        for user_connections in self.active_connections[session_id].values():
            total_connections += len(user_connections)
        
        return total_connections
    
    def update_connection_activity(self, connection_id: str):
        """Update the last activity timestamp for a connection."""
        if connection_id in self.connection_metadata:
            self.connection_metadata[connection_id]['last_activity'] = datetime.utcnow()
            logger.debug(f"Updated activity for connection {connection_id}")
    
    def get_user_connection_count(self, session_id: str, user_id: str) -> int:
        """Get number of connections for specific user in session."""
        if (session_id not in self.active_connections or 
            user_id not in self.active_connections[session_id]):
            return 0
        
        return len(self.active_connections[session_id][user_id])
    
    async def check_rate_limit(self, user_id: str, session_id: str, max_requests: int = 10, window: int = 60) -> bool:
        """Check if user has exceeded rate limits."""
        try:
            now = datetime.utcnow()
            window_start = now - timedelta(seconds=window)
            
            # Check user rate limit
            if user_id in self.user_message_counts:
                # Clean old timestamps
                self.user_message_counts[user_id] = [
                    ts for ts in self.user_message_counts[user_id] 
                    if ts > window_start
                ]
                
                if len(self.user_message_counts[user_id]) >= max_requests:
                    logger.warning(f"User {user_id} exceeded rate limit: {len(self.user_message_counts[user_id])} requests in {window}s")
                    return False
            
            # Check session rate limit
            if session_id in self.session_message_counts:
                # Clean old timestamps
                self.session_message_counts[session_id] = [
                    ts for ts in self.session_message_counts[session_id] 
                    if ts > window_start
                ]
                
                if len(self.session_message_counts[session_id]) >= max_requests * 2:  # Higher limit for session
                    logger.warning(f"Session {session_id} exceeded rate limit: {len(self.session_message_counts[session_id])} requests in {window}s")
                    return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error checking rate limit for user {user_id}: {e}")
            return False
    
    def record_message(self, user_id: str, session_id: str):
        """Record message for rate limiting."""
        try:
            now = datetime.utcnow()
            
            if user_id not in self.user_message_counts:
                self.user_message_counts[user_id] = []
            if session_id not in self.session_message_counts:
                self.session_message_counts[session_id] = []
            
            self.user_message_counts[user_id].append(now)
            self.session_message_counts[session_id].append(now)
            
        except Exception as e:
            logger.error(f"Error recording message for user {user_id}: {e}")
    
    def get_connection_stats(self) -> Dict[str, Any]:
        """Get connection statistics."""
        try:
            total_sessions = len(self.active_connections)
            total_users = sum(len(users) for users in self.active_connections.values())
            total_connections = sum(
                len(connections) 
                for users in self.active_connections.values() 
                for connections in users.values()
            )
            total_active_tasks = sum(len(tasks) for tasks in self.active_tasks.values())
            
            return {
                'total_sessions': total_sessions,
                'total_users': total_users,
                'total_connections': total_connections,
                'total_active_tasks': total_active_tasks,
                'sessions': {
                    session_id: {
                        'user_count': len(users),
                        'connection_count': sum(len(conns) for conns in users.values()),
                        'active_tasks': len(self.active_tasks.get(session_id, set()))
                    }
                    for session_id, users in self.active_connections.items()
                },
                'timestamp': datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting connection stats: {e}")
            return {'error': str(e)}
    
    def _start_cleanup_task(self):
        """Start background cleanup task."""
        try:
            if self._cleanup_task is None or self._cleanup_task.done():
                # Only create task if there's a running event loop
                loop = asyncio.get_running_loop()
                self._cleanup_task = loop.create_task(self._cleanup_loop())
        except RuntimeError:
            # No event loop running, skip cleanup task creation
            # It will be created when the first async method is called
            pass
    
    def _ensure_cleanup_task(self):
        """Ensure cleanup task is running."""
        if self._cleanup_task is None or self._cleanup_task.done():
            self._start_cleanup_task()
    
    def _start_redis_subscriber(self):
        """Start Redis subscriber for responses from Celery workers."""
        try:
            if self._redis_subscriber_task is None or self._redis_subscriber_task.done():
                # Only create task if there's a running event loop
                loop = asyncio.get_running_loop()
                self._redis_subscriber_task = loop.create_task(self._redis_subscriber_loop())
        except RuntimeError:
            # No event loop running, skip subscriber task creation
            # It will be created when the first async method is called
            pass
    
    def _ensure_redis_subscriber(self):
        """Ensure Redis subscriber task is running."""
        try:
            if self._redis_subscriber_task is None or self._redis_subscriber_task.done():
                loop = asyncio.get_running_loop()
                self._redis_subscriber_task = loop.create_task(self._redis_subscriber_loop())
                logger.info("Redis subscriber task started")
        except RuntimeError as e:
            # No event loop running, skip subscriber task creation
            logger.warning(f"No event loop running for Redis subscriber: {e}")
        except Exception as e:
            logger.error(f"Error starting Redis subscriber: {e}")
    
    async def _redis_subscriber_loop(self):
        """Redis subscriber loop for receiving responses from Celery workers."""
        try:
            import redis.asyncio as redis
            
            logger.info("Starting Redis subscriber loop...")
            
            # Create Redis client
            redis_client = redis.from_url("redis://redis:6379/0", decode_responses=True)
            
            # Subscribe to websocket responses and user status updates channels
            pubsub = redis_client.pubsub()
            await pubsub.subscribe('websocket_responses', 'user_status_updates')
            
            logger.info("Redis subscriber started for websocket responses and user status updates")
            
            async for message in pubsub.listen():
                if message['type'] == 'message':
                    try:
                        # Parse the message
                        message_data = json.loads(message['data'])
                        
                        # Check which channel the message came from
                        if message['channel'] == 'websocket_responses':
                            # Forward to WebSocket connection
                            await self._handle_redis_response(message_data)
                        elif message['channel'] == 'user_status_updates':
                            # Handle user status update
                            await self._handle_user_status_update(message_data)
                        
                    except Exception as e:
                        logger.error(f"Error handling Redis message: {e}")
            
        except Exception as e:
            logger.error(f"Redis subscriber error: {e}")
    
    async def _handle_redis_response(self, response_data: Dict[str, Any]):
        """Handle response received from Redis."""
        try:
            session_id = response_data.get('session_id')
            user_id = response_data.get('user_id')
            response = response_data.get('response')
            task_id = response_data.get('task_id')
            
            if not all([session_id, user_id, response]):
                logger.warning(f"Incomplete response data: {response_data}")
                return
            
            # Send response to user via WebSocket
            success = await self.send_to_user(session_id, user_id, response)
            
            if success:
                logger.info(f"Forwarded Redis response for task {task_id} to user {user_id}")
            else:
                logger.warning(f"Failed to forward Redis response for task {task_id} to user {user_id}")
                
        except Exception as e:
            logger.error(f"Error handling Redis response: {e}")
    
    async def _handle_user_status_update(self, status_data: Dict[str, Any]):
        """Handle user status update received from Redis."""
        try:
            user_id = status_data.get('data', {}).get('user_id')
            session_id = status_data.get('data', {}).get('session_id')
            is_busy = status_data.get('data', {}).get('is_busy', False)
            
            if not user_id:
                logger.warning(f"Incomplete user status update data: {status_data}")
                return
            
            # Update the main server's connection manager state
            if not is_busy:
                # User is no longer busy, clear any remaining tasks
                if user_id in self.user_tasks:
                    self.user_tasks[user_id].clear()
                    logger.info(f"Cleared user tasks for user {user_id} from main server state")
                
                # Also clear from session tasks
                for session_id_key, task_set in self.active_tasks.items():
                    if session_id_key == session_id:
                        # Remove tasks for this user from this session
                        tasks_to_remove = set()
                        for task_id in task_set:
                            if user_id in task_id:  # Task IDs contain user_id
                                tasks_to_remove.add(task_id)
                        for task_id in tasks_to_remove:
                            task_set.discard(task_id)
                        logger.info(f"Cleared {len(tasks_to_remove)} tasks for user {user_id} from session {session_id}")
            
            # Forward the status update to the frontend
            await self.send_to_user(session_id, user_id, status_data)
            logger.info(f"Processed and forwarded user status update for user {user_id}")
            
        except Exception as e:
            logger.error(f"Error handling user status update: {e}")
    
    async def _cleanup_loop(self):
        """Background cleanup loop."""
        while True:
            try:
                await asyncio.sleep(300)  # Run every 5 minutes
                await self._cleanup_inactive_connections()
                await self._cleanup_old_rate_limits()
                self.cleanup_corrupted_connections()
            except Exception as e:
                logger.error(f"Error in cleanup loop: {e}")
    
    async def _cleanup_inactive_connections(self):
        """Clean up inactive connections."""
        try:
            now = datetime.utcnow()
            inactive_threshold = now - timedelta(hours=2)  # 2 hours inactive (more reasonable for long AI tasks)
            
            inactive_connections = []
            
            for connection_id, metadata in self.connection_metadata.items():
                last_activity = metadata.get('last_activity')
                if last_activity and last_activity < inactive_threshold:
                    inactive_connections.append(connection_id)
            
            # Remove inactive connections (but not if they have active tasks)
            for connection_id in inactive_connections:
                metadata = self.connection_metadata.get(connection_id, {})
                session_id = metadata.get('session_id')
                user_id = metadata.get('user_id')
                
                if session_id and user_id:
                    # Check if this user has active tasks - don't cleanup if they do
                    if user_id in self.user_tasks and self.user_tasks[user_id]:
                        logger.debug(f"Skipping cleanup for connection {connection_id} - user {user_id} has active tasks")
                        continue
                    
                    # Check if this session has active tasks - don't cleanup if it does
                    if session_id in self.active_tasks and self.active_tasks[session_id]:
                        logger.debug(f"Skipping cleanup for connection {connection_id} - session {session_id} has active tasks")
                        continue
                    
                    self.disconnect_user(session_id, user_id, connection_id)
            
            if inactive_connections:
                logger.info(f"Cleaned up {len(inactive_connections)} inactive connections")
                
        except Exception as e:
            logger.error(f"Error cleaning up inactive connections: {e}")
    
    async def _cleanup_old_rate_limits(self):
        """Clean up old rate limiting data."""
        try:
            now = datetime.utcnow()
            cleanup_threshold = now - timedelta(hours=1)  # Keep 1 hour of data
            
            # Clean user message counts
            for user_id in list(self.user_message_counts.keys()):
                self.user_message_counts[user_id] = [
                    ts for ts in self.user_message_counts[user_id] 
                    if ts > cleanup_threshold
                ]
                if not self.user_message_counts[user_id]:
                    del self.user_message_counts[user_id]
            
            # Clean session message counts
            for session_id in list(self.session_message_counts.keys()):
                self.session_message_counts[session_id] = [
                    ts for ts in self.session_message_counts[session_id] 
                    if ts > cleanup_threshold
                ]
                if not self.session_message_counts[session_id]:
                    del self.session_message_counts[session_id]
                    
        except Exception as e:
            logger.error(f"Error cleaning up old rate limits: {e}")
    
    def cleanup_corrupted_connections(self):
        """Clean up any corrupted connection data structures."""
        try:
            corrupted_sessions = []
            
            for session_id, session_data in self.active_connections.items():
                if not isinstance(session_data, dict):
                    logger.error(f"Corrupted session data for {session_id}: {type(session_data)}")
                    corrupted_sessions.append(session_id)
                    continue
                
                corrupted_users = []
                for user_id, user_data in session_data.items():
                    if not isinstance(user_id, str):
                        logger.error(f"Corrupted user_id in session {session_id}: {type(user_id)}")
                        corrupted_users.append(user_id)
                        continue
                    
                    if not isinstance(user_data, dict):
                        logger.error(f"Corrupted user data for {user_id} in session {session_id}: {type(user_data)}")
                        corrupted_users.append(user_id)
                        continue
                    
                    corrupted_connections = []
                    for connection_id, websocket in user_data.items():
                        if not isinstance(connection_id, str):
                            logger.error(f"Corrupted connection_id for user {user_id} in session {session_id}: {type(connection_id)}")
                            corrupted_connections.append(connection_id)
                            continue
                    
                    # Remove corrupted connections
                    for connection_id in corrupted_connections:
                        del user_data[connection_id]
                
                # Remove corrupted users
                for user_id in corrupted_users:
                    del session_data[user_id]
            
            # Remove corrupted sessions
            for session_id in corrupted_sessions:
                del self.active_connections[session_id]
            
            if corrupted_sessions:
                logger.info(f"Cleaned up {len(corrupted_sessions)} corrupted sessions")
                
        except Exception as e:
            logger.error(f"Error cleaning up corrupted connections: {e}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")


# Global instance
concurrent_connection_manager = ConcurrentConnectionManager()
