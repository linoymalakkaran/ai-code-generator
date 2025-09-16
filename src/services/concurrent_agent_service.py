"""
Concurrent Agent Service for async AI processing with task queuing.
"""
import sys
import os
import asyncio
import logging
from typing import Dict, Any, Optional, List, AsyncGenerator
from datetime import datetime

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from services.task_queue_service import task_queue_service
from services.agent_service import AgentService
from managers.session_isolation_manager import session_isolation_manager
from managers.concurrent_connection_manager import concurrent_connection_manager
from models.message import Message, MessageType
from celery_config import TASK_PRIORITY_HIGH, TASK_PRIORITY_NORMAL, TASK_PRIORITY_LOW

logger = logging.getLogger(__name__)


class ConcurrentAgentService:
    """Service for handling AI operations with concurrent processing support."""
    
    def __init__(self):
        self.task_queue = task_queue_service
        self.agent_service = AgentService()
        self.isolation_manager = session_isolation_manager
        self.connection_manager = concurrent_connection_manager
        
        # Processing statistics
        self.stats = {
            'total_requests': 0,
            'queued_requests': 0,
            'processing_requests': 0,
            'completed_requests': 0,
            'failed_requests': 0,
            'avg_queue_time': 0,
            'avg_processing_time': 0
        }
    
    async def send_feedback_async(
        self,
        session_id: str,
        user_id: str,
        feedback: str,
        attached_files: Optional[List] = None,
        priority: int = TASK_PRIORITY_NORMAL,
        jwt_token: str = None
    ) -> str:
        """
        Enqueue user feedback processing and return task ID.
        
        Args:
            session_id: Session identifier
            user_id: User identifier
            feedback: User feedback text
            attached_files: Optional attached files
            priority: Task priority (1=high, 5=normal, 9=low)
            
        Returns:
            Task ID for tracking
        """
        try:
            # Check rate limits
            if not await self.connection_manager.check_rate_limit(user_id, session_id):
                raise ValueError("Rate limit exceeded")
            
            # Get isolated container for user
            container_id = await self.isolation_manager.get_session_container(session_id, user_id)
            
            # Prepare task data
            task_data = {
                'feedback': feedback,
                'attached_files': attached_files or [],
                'container_id': container_id,
                'session_id': session_id,
                'user_id': user_id,
                'request_type': 'user_feedback'
            }
            
            # Enqueue task
            task_id = await self.task_queue.enqueue_ai_task(
                task_type='user_feedback',
                session_id=session_id,
                user_id=user_id,
                data=task_data,
                priority=priority,
                jwt_token=jwt_token
            )
            
            # Track task in connection manager
            self.connection_manager.add_user_task(session_id, user_id, task_id)
            
            # Update statistics
            self.stats['total_requests'] += 1
            self.stats['queued_requests'] += 1
            
            # Send task queued notification
            await self._send_task_notification(
                session_id, user_id, 'task_queued',
                {
                    'task_id': task_id,
                    'message': 'Your request has been queued for processing',
                    'queue_position': await self._get_queue_position(user_id)
                }
            )
            
            logger.info(f"Enqueued feedback task {task_id} for user {user_id} in session {session_id}")
            return task_id
            
        except Exception as e:
            logger.error(f"Error enqueueing feedback for user {user_id}: {e}")
            raise
    
    async def send_chat_message_async(
        self,
        session_id: str,
        user_id: str,
        message: str,
        attached_files: Optional[List] = None,
        priority: int = TASK_PRIORITY_NORMAL
    ) -> str:
        """
        Enqueue chat message processing and return task ID.
        
        Args:
            session_id: Session identifier
            user_id: User identifier
            message: Chat message text
            attached_files: Optional attached files
            priority: Task priority (1=high, 5=normal, 9=low)
            
        Returns:
            Task ID for tracking
        """
        try:
            # Check rate limits
            if not await self.connection_manager.check_rate_limit(user_id, session_id):
                raise ValueError("Rate limit exceeded")
            
            # Get isolated container for user
            container_id = await self.isolation_manager.get_session_container(session_id, user_id)
            
            # Prepare task data
            task_data = {
                'message': message,
                'attached_files': attached_files or [],
                'container_id': container_id,
                'session_id': session_id,
                'user_id': user_id,
                'request_type': 'chat_message'
            }
            
            # Enqueue task
            task_id = await self.task_queue.enqueue_ai_task(
                task_type='chat_message',
                session_id=session_id,
                user_id=user_id,
                data=task_data,
                priority=priority
            )
            
            # Track task in connection manager
            self.connection_manager.add_user_task(session_id, user_id, task_id)
            
            # Update statistics
            self.stats['total_requests'] += 1
            self.stats['queued_requests'] += 1
            
            # Send task queued notification
            await self._send_task_notification(
                session_id, user_id, 'task_queued',
                {
                    'task_id': task_id,
                    'message': 'Your chat message has been queued for processing',
                    'queue_position': await self._get_queue_position(user_id)
                }
            )
            
            logger.info(f"Enqueued chat task {task_id} for user {user_id} in session {session_id}")
            return task_id
            
        except Exception as e:
            logger.error(f"Error enqueueing chat message for user {user_id}: {e}")
            raise
    
    async def process_file_upload_async(
        self,
        session_id: str,
        user_id: str,
        files: List[Dict[str, Any]],
        priority: int = TASK_PRIORITY_NORMAL
    ) -> str:
        """
        Enqueue file upload processing and return task ID.
        
        Args:
            session_id: Session identifier
            user_id: User identifier
            files: List of uploaded files
            priority: Task priority (1=high, 5=normal, 9=low)
            
        Returns:
            Task ID for tracking
        """
        try:
            # Check rate limits
            if not await self.connection_manager.check_rate_limit(user_id, session_id):
                raise ValueError("Rate limit exceeded")
            
            # Get isolated container for user
            container_id = await self.isolation_manager.get_session_container(session_id, user_id)
            
            # Prepare task data
            task_data = {
                'files': files,
                'container_id': container_id,
                'session_id': session_id,
                'user_id': user_id,
                'request_type': 'file_upload'
            }
            
            # Enqueue task
            task_id = await self.task_queue.enqueue_ai_task(
                task_type='file_upload',
                session_id=session_id,
                user_id=user_id,
                data=task_data,
                priority=priority
            )
            
            # Track task in connection manager
            self.connection_manager.add_user_task(session_id, user_id, task_id)
            
            # Update statistics
            self.stats['total_requests'] += 1
            self.stats['queued_requests'] += 1
            
            # Send task queued notification
            await self._send_task_notification(
                session_id, user_id, 'task_queued',
                {
                    'task_id': task_id,
                    'message': f'Processing {len(files)} uploaded files',
                    'queue_position': await self._get_queue_position(user_id)
                }
            )
            
            logger.info(f"Enqueued file upload task {task_id} for user {user_id} in session {session_id}")
            return task_id
            
        except Exception as e:
            logger.error(f"Error enqueueing file upload for user {user_id}: {e}")
            raise
    
    async def get_task_status(self, task_id: str, user_id: str) -> Dict[str, Any]:
        """Get status of a specific task."""
        try:
            # Get task status from queue service
            status = await self.task_queue.get_task_status(task_id)
            
            # Add user-specific information
            status['user_id'] = user_id
            status['is_user_task'] = task_id in self.connection_manager.user_tasks.get(user_id, set())
            
            return status
            
        except Exception as e:
            logger.error(f"Error getting task status for {task_id}: {e}")
            return {
                'task_id': task_id,
                'status': 'UNKNOWN',
                'error': str(e)
            }
    
    async def cancel_task(self, task_id: str, user_id: str) -> bool:
        """Cancel a task if it belongs to the user."""
        try:
            # Cancel task in queue service
            success = await self.task_queue.cancel_task(task_id, user_id)
            
            if success:
                # Remove from connection manager tracking
                # Find session for this task
                for session_id, tasks in self.connection_manager.active_tasks.items():
                    if task_id in tasks:
                        self.connection_manager.remove_user_task(session_id, user_id, task_id)
                        break
                
                # Send cancellation notification
                await self._send_task_notification(
                    session_id, user_id, 'task_cancelled',
                    {
                        'task_id': task_id,
                        'message': 'Task has been cancelled'
                    }
                )
                
                logger.info(f"Cancelled task {task_id} for user {user_id}")
            
            return success
            
        except Exception as e:
            logger.error(f"Error cancelling task {task_id}: {e}")
            return False
    
    async def get_user_queue_status(self, user_id: str) -> Dict[str, Any]:
        """Get user's queue status and position."""
        try:
            # Get queue position from task queue service
            queue_status = await self.task_queue.get_user_queue_position(user_id)
            
            # Add connection manager information
            user_task_count = self.connection_manager.get_user_task_count(user_id)
            is_busy = self.connection_manager.is_user_busy(user_id)
            
            queue_status.update({
                'user_id': user_id,
                'active_tasks': user_task_count,
                'is_busy': is_busy,
                'can_submit_new': not is_busy and user_task_count < 5  # Max 5 concurrent tasks
            })
            
            return queue_status
            
        except Exception as e:
            logger.error(f"Error getting queue status for user {user_id}: {e}")
            return {
                'user_id': user_id,
                'error': str(e)
            }
    
    async def get_processing_stats(self) -> Dict[str, Any]:
        """Get processing statistics."""
        try:
            # Get queue service stats
            queue_stats = await self.task_queue.get_queue_status()
            
            # Get connection manager stats
            connection_stats = self.connection_manager.get_connection_stats()
            
            # Get isolation manager stats
            isolation_stats = await self.isolation_manager.get_resource_stats()
            
            # Combine all stats
            combined_stats = {
                'processing_stats': self.stats.copy(),
                'queue_stats': queue_stats,
                'connection_stats': connection_stats,
                'isolation_stats': isolation_stats,
                'timestamp': datetime.utcnow().isoformat()
            }
            
            return combined_stats
            
        except Exception as e:
            logger.error(f"Error getting processing stats: {e}")
            return {
                'error': str(e),
                'timestamp': datetime.utcnow().isoformat()
            }
    
    async def _send_task_notification(
        self,
        session_id: str,
        user_id: str,
        notification_type: str,
        data: Dict[str, Any]
    ):
        """Send task status notification to user."""
        try:
            notification = Message.new(
                MessageType.TASK_STATUS,
                {
                    'notification_type': notification_type,
                    'data': data,
                    'timestamp': datetime.utcnow().isoformat()
                },
                session_id=session_id
            ).to_dict()
            
            # Send to user
            await self.connection_manager.send_to_user(session_id, user_id, notification)
            
        except Exception as e:
            logger.error(f"Error sending task notification: {e}")
    
    async def _get_queue_position(self, user_id: str) -> int:
        """Get user's position in queue."""
        try:
            queue_status = await self.task_queue.get_user_queue_position(user_id)
            return queue_status.get('position', 0)
        except Exception as e:
            logger.error(f"Error getting queue position for user {user_id}: {e}")
            return 0
    
    def _calculate_priority(self, user_id: str, request_type: str) -> int:
        """
        Calculate task priority based on user and request type.
        
        Args:
            user_id: User identifier
            request_type: Type of request (user_feedback, chat_message, file_upload)
            
        Returns:
            Priority level (1=high, 5=normal, 9=low)
        """
        try:
            # Base priority
            priority = TASK_PRIORITY_NORMAL
            
            # Adjust based on request type
            if request_type == 'user_feedback':
                priority = TASK_PRIORITY_HIGH  # User feedback is high priority
            elif request_type == 'chat_message':
                priority = TASK_PRIORITY_NORMAL  # Chat messages are normal priority
            elif request_type == 'file_upload':
                priority = TASK_PRIORITY_LOW  # File uploads are low priority
            
            # TODO: Add user tier-based priority adjustment
            # Premium users could get higher priority
            
            return priority
            
        except Exception as e:
            logger.error(f"Error calculating priority: {e}")
            return TASK_PRIORITY_NORMAL
    
    async def health_check(self) -> Dict[str, Any]:
        """Perform health check for the concurrent agent service."""
        try:
            # Check task queue health
            queue_health = await self.task_queue.get_queue_status()
            
            # Check connection manager health
            connection_health = self.connection_manager.get_connection_stats()
            
            # Check isolation manager health
            isolation_health = await self.isolation_manager.get_resource_stats()
            
            # Determine overall health
            is_healthy = (
                'error' not in queue_health and
                'error' not in connection_health and
                'error' not in isolation_health
            )
            
            return {
                'status': 'healthy' if is_healthy else 'unhealthy',
                'queue_health': queue_health,
                'connection_health': connection_health,
                'isolation_health': isolation_health,
                'processing_stats': self.stats.copy(),
                'timestamp': datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return {
                'status': 'unhealthy',
                'error': str(e),
                'timestamp': datetime.utcnow().isoformat()
            }


# Global instance
concurrent_agent_service = ConcurrentAgentService()
