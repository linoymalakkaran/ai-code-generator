"""
Task Queue Service for managing async AI processing tasks.
"""
import sys
import os
import time
import uuid
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from celery_config import celery_app, TASK_PRIORITY_HIGH, TASK_PRIORITY_NORMAL, TASK_PRIORITY_LOW
from models.message import Message, MessageType

logger = logging.getLogger(__name__)


class TaskQueueService:
    """Service for managing async task queuing and processing."""
    
    def __init__(self):
        self.celery_app = celery_app
        self.active_tasks: Dict[str, Dict[str, Any]] = {}  # task_id -> task_info
        self.user_task_counts: Dict[str, int] = {}  # user_id -> active_task_count
        self.session_tasks: Dict[str, List[str]] = {}  # session_id -> [task_ids]
    
    async def enqueue_ai_task(
        self,
        task_type: str,
        session_id: str,
        user_id: str,
        data: Dict[str, Any],
        priority: int = TASK_PRIORITY_NORMAL,
        delay: int = 0,
        jwt_token: str = None
    ) -> str:
        """
        Enqueue AI processing task with priority and delay.
        
        Args:
            task_type: Type of task (user_feedback, chat_message, file_upload)
            session_id: Session identifier
            user_id: User identifier
            data: Task data payload
            priority: Task priority (1=high, 5=normal, 9=low)
            delay: Delay in seconds before processing
            
        Returns:
            Task ID for tracking
        """
        try:
            # Generate unique task ID
            task_id = f"{task_type}_{session_id}_{user_id}_{int(time.time())}_{str(uuid.uuid4())[:8]}"
            
            # Check user rate limits
            if not await self._check_rate_limits(user_id, session_id):
                raise ValueError(f"Rate limit exceeded for user {user_id}")
            
            # Prepare task payload
            task_payload = {
                'task_id': task_id,
                'task_type': task_type,
                'session_id': session_id,
                'user_id': user_id,
                'data': data,
                'created_at': datetime.utcnow().isoformat(),
                'priority': priority,
                'jwt_token': jwt_token  # Include JWT token for RLS operations
            }
            
            # Enqueue task with Celery
            result = self.celery_app.send_task(
                'process_ai_request',
                args=[task_payload],
                task_id=task_id,
                priority=priority,
                countdown=delay,
                expires=datetime.utcnow() + timedelta(minutes=10)  # 10 minute expiry
            )
            
            # Track task
            self._track_task(task_id, task_payload)
            
            logger.info(f"Enqueued task {task_id} for user {user_id} in session {session_id}")
            return task_id
            
        except Exception as e:
            logger.error(f"Failed to enqueue task for user {user_id}: {e}")
            raise
    
    async def enqueue_chat_task(
        self,
        session_id: str,
        user_id: str,
        message: str,
        attached_files: Optional[List] = None,
        priority: int = TASK_PRIORITY_NORMAL
    ) -> str:
        """Enqueue chat message processing task."""
        data = {
            'message': message,
            'attached_files': attached_files or [],
            'task_type': 'chat_message'
        }
        
        return await self.enqueue_ai_task(
            task_type='chat_message',
            session_id=session_id,
            user_id=user_id,
            data=data,
            priority=priority
        )
    
    async def enqueue_feedback_task(
        self,
        session_id: str,
        user_id: str,
        feedback: str,
        attached_files: Optional[List] = None,
        priority: int = TASK_PRIORITY_NORMAL
    ) -> str:
        """Enqueue user feedback processing task."""
        data = {
            'feedback': feedback,
            'attached_files': attached_files or [],
            'task_type': 'user_feedback'
        }
        
        return await self.enqueue_ai_task(
            task_type='user_feedback',
            session_id=session_id,
            user_id=user_id,
            data=data,
            priority=priority
        )
    
    async def get_task_status(self, task_id: str) -> Dict[str, Any]:
        """Get current status of a task."""
        try:
            # Get task from Celery
            result = self.celery_app.AsyncResult(task_id)
            
            status_info = {
                'task_id': task_id,
                'status': result.status,
                'result': result.result if result.ready() else None,
                'traceback': result.traceback if result.failed() else None,
                'date_done': result.date_done.isoformat() if result.date_done else None
            }
            
            # Add local tracking info
            if task_id in self.active_tasks:
                status_info.update(self.active_tasks[task_id])
            
            return status_info
            
        except Exception as e:
            logger.error(f"Failed to get task status for {task_id}: {e}")
            return {
                'task_id': task_id,
                'status': 'UNKNOWN',
                'error': str(e)
            }
    
    async def cancel_task(self, task_id: str, user_id: str) -> bool:
        """Cancel a task if it belongs to the user."""
        try:
            if task_id in self.active_tasks:
                task_info = self.active_tasks[task_id]
                if task_info.get('user_id') == user_id:
                    # Cancel in Celery
                    self.celery_app.control.revoke(task_id, terminate=True)
                    
                    # Remove from tracking
                    self._untrack_task(task_id)
                    
                    logger.info(f"Cancelled task {task_id} for user {user_id}")
                    return True
            
            return False
            
        except Exception as e:
            logger.error(f"Failed to cancel task {task_id}: {e}")
            return False
    
    async def get_queue_status(self) -> Dict[str, Any]:
        """Get current queue status and metrics."""
        try:
            # Get queue lengths from Celery
            inspect = self.celery_app.control.inspect()
            active_tasks = inspect.active()
            scheduled_tasks = inspect.scheduled()
            reserved_tasks = inspect.reserved()
            
            # Calculate metrics
            total_active = sum(len(tasks) for tasks in (active_tasks or {}).values())
            total_scheduled = sum(len(tasks) for tasks in (scheduled_tasks or {}).values())
            total_reserved = sum(len(tasks) for tasks in (reserved_tasks or {}).values())
            
            return {
                'active_tasks': total_active,
                'scheduled_tasks': total_scheduled,
                'reserved_tasks': total_reserved,
                'total_queued': total_active + total_scheduled + total_reserved,
                'user_task_counts': self.user_task_counts.copy(),
                'session_task_counts': {sid: len(tasks) for sid, tasks in self.session_tasks.items()},
                'timestamp': datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Failed to get queue status: {e}")
            return {
                'error': str(e),
                'timestamp': datetime.utcnow().isoformat()
            }
    
    async def get_user_queue_position(self, user_id: str) -> Dict[str, Any]:
        """Get user's position in queue and estimated wait time."""
        try:
            user_tasks = [task_id for task_id, info in self.active_tasks.items() 
                         if info.get('user_id') == user_id]
            
            if not user_tasks:
                return {
                    'user_id': user_id,
                    'position': 0,
                    'estimated_wait_time': 0,
                    'active_tasks': 0
                }
            
            # Get queue status
            queue_status = await self.get_queue_status()
            total_queued = queue_status.get('total_queued', 0)
            
            # Estimate position (simplified calculation)
            position = min(len(user_tasks), total_queued)
            
            # Estimate wait time (assume 30s per task on average)
            estimated_wait_time = position * 30
            
            return {
                'user_id': user_id,
                'position': position,
                'estimated_wait_time': estimated_wait_time,
                'active_tasks': len(user_tasks)
            }
            
        except Exception as e:
            logger.error(f"Failed to get user queue position for {user_id}: {e}")
            return {
                'user_id': user_id,
                'error': str(e)
            }
    
    def _track_task(self, task_id: str, task_info: Dict[str, Any]):
        """Track task in local registry."""
        self.active_tasks[task_id] = task_info
        
        # Update user task count
        user_id = task_info.get('user_id')
        if user_id:
            self.user_task_counts[user_id] = self.user_task_counts.get(user_id, 0) + 1
        
        # Update session tasks
        session_id = task_info.get('session_id')
        if session_id:
            if session_id not in self.session_tasks:
                self.session_tasks[session_id] = []
            self.session_tasks[session_id].append(task_id)
    
    def _untrack_task(self, task_id: str):
        """Remove task from local registry."""
        if task_id in self.active_tasks:
            task_info = self.active_tasks[task_id]
            
            # Update user task count
            user_id = task_info.get('user_id')
            if user_id and user_id in self.user_task_counts:
                self.user_task_counts[user_id] = max(0, self.user_task_counts[user_id] - 1)
            
            # Update session tasks
            session_id = task_info.get('session_id')
            if session_id and session_id in self.session_tasks:
                if task_id in self.session_tasks[session_id]:
                    self.session_tasks[session_id].remove(task_id)
            
            # Remove from active tasks
            del self.active_tasks[task_id]
    
    async def _check_rate_limits(self, user_id: str, session_id: str) -> bool:
        """Check if user has exceeded rate limits."""
        try:
            # Check user task count
            user_task_count = self.user_task_counts.get(user_id, 0)
            if user_task_count >= 5:  # Max 5 concurrent tasks per user
                logger.warning(f"User {user_id} exceeded concurrent task limit")
                return False
            
            # Check session task count
            session_task_count = len(self.session_tasks.get(session_id, []))
            if session_task_count >= 10:  # Max 10 concurrent tasks per session
                logger.warning(f"Session {session_id} exceeded concurrent task limit")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error checking rate limits for user {user_id}: {e}")
            return False
    
    async def cleanup_completed_tasks(self):
        """Clean up completed tasks from tracking."""
        try:
            completed_tasks = []
            
            for task_id, task_info in self.active_tasks.items():
                try:
                    result = self.celery_app.AsyncResult(task_id)
                    if result.ready():  # Task is completed
                        completed_tasks.append(task_id)
                except Exception:
                    # If we can't check status, assume it's completed
                    completed_tasks.append(task_id)
            
            # Remove completed tasks
            for task_id in completed_tasks:
                self._untrack_task(task_id)
            
            if completed_tasks:
                logger.info(f"Cleaned up {len(completed_tasks)} completed tasks")
                
        except Exception as e:
            logger.error(f"Error cleaning up completed tasks: {e}")


# Global instance
task_queue_service = TaskQueueService()
