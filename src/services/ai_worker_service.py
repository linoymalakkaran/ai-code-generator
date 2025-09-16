"""
AI Worker Service for processing AI requests in background workers.
"""
import sys
import os
import asyncio
import json
import logging
import traceback
from typing import Dict, Any, Optional, List
from datetime import datetime

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from celery_config import celery_app
from services.agent_service import AgentService
from services.task_queue_service import task_queue_service
from managers.concurrent_connection_manager import concurrent_connection_manager
from models.message import Message, MessageType

logger = logging.getLogger(__name__)


class AIWorkerService:
    """Service for processing AI requests in background workers."""
    
    def __init__(self):
        self.agent_service = AgentService()
        self.task_queue = task_queue_service
        self.connection_manager = concurrent_connection_manager
        self.processing_stats = {
            'total_processed': 0,
            'successful_tasks': 0,
            'failed_tasks': 0,
            'avg_processing_time': 0
        }
    
    async def process_ai_request(self, task_payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process AI request in background worker.
        
        Args:
            task_payload: Task payload containing task_id, task_type, session_id, user_id, data
            
        Returns:
            Processing result
        """
        task_id = task_payload.get('task_id', 'unknown')
        session_id = task_payload.get('session_id', 'unknown')
        user_id = task_payload.get('user_id', 'unknown')
        task_type = task_payload.get('task_type', 'unknown')
        jwt_token = task_payload.get('jwt_token')
        
        print(f"🚀 Starting AI request processing for task: {task_id}")
        print(f"📋 Task details - Session: {session_id}, User: {user_id}, Type: {task_type}")
        logger.info(f"Starting AI request processing for task: {task_id}, session: {session_id}, user: {user_id}, type: {task_type}")
        
        data = task_payload.get('data', {})
        
        start_time = datetime.utcnow()
        
        try:
            logger.info(f"Processing task {task_id} of type {task_type} for user {user_id}")
            
            # Send task started notification
            await self._send_task_notification(
                session_id, user_id, 'task_started', 
                {'task_id': task_id, 'message': 'AI processing started'}
            )
            
            # Process based on task type
            if task_type == 'user_feedback':
                result = await self._process_user_feedback(session_id, user_id, data, task_id, jwt_token)
            elif task_type == 'chat_message':
                result = await self._process_chat_message(session_id, user_id, data, task_id, jwt_token)
            elif task_type == 'file_upload':
                result = await self._process_file_upload(session_id, user_id, data, task_id, jwt_token)
            else:
                raise ValueError(f"Unknown task type: {task_type}")
            
            # Update stats
            processing_time = (datetime.utcnow() - start_time).total_seconds()
            self._update_stats(True, processing_time)
            
            # Send task completed notification
            await self._send_task_notification(
                session_id, user_id, 'task_completed',
                {'task_id': task_id, 'message': 'AI processing completed', 'processing_time': processing_time}
            )
            
            # Clear user busy state by removing task from tracking
            from managers.concurrent_connection_manager import concurrent_connection_manager
            from services.task_queue_service import task_queue_service
            
            # Remove from connection manager
            concurrent_connection_manager.remove_user_task(session_id, user_id, task_id)
            
            # Remove from task queue service
            task_queue_service._untrack_task(task_id)
            
            # Send user status update to frontend via Redis
            try:
                import redis.asyncio as redis
                redis_client = redis.Redis(host='redis', port=6379, db=0, decode_responses=True)
                
                status_update = {
                    "type": "user_status_update",
                    "data": {
                        "user_id": user_id,
                        "session_id": session_id,
                        "is_busy": False,
                        "active_tasks": 0,
                        "can_submit_new": True,
                        "message": "Ready for new requests"
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
                
                # Publish to Redis so main server can receive it
                await redis_client.publish("user_status_updates", json.dumps(status_update))
                logger.info(f"Published user status update to Redis for user {user_id}")
                
                await redis_client.close()
            except Exception as e:
                logger.error(f"Failed to send user status update via Redis: {e}")
            
            logger.info(f"Cleared user busy state for user {user_id} after task {task_id} completion")
            
            logger.info(f"Successfully processed task {task_id} in {processing_time:.2f}s")
            return {
                'status': 'success',
                'task_id': task_id,
                'result': result,
                'processing_time': processing_time
            }
            
        except Exception as e:
            # Update stats
            processing_time = (datetime.utcnow() - start_time).total_seconds()
            self._update_stats(False, processing_time)
            
            error_msg = f"Error processing task {task_id}: {str(e)}"
            logger.error(error_msg)
            logger.error(traceback.format_exc())
            
            # Send error notification
            await self._send_task_notification(
                session_id, user_id, 'task_failed',
                {'task_id': task_id, 'error': str(e), 'message': 'AI processing failed'}
            )
            
            # Clear user busy state by removing task from tracking even on error
            from managers.concurrent_connection_manager import concurrent_connection_manager
            from services.task_queue_service import task_queue_service
            
            # Remove from connection manager
            concurrent_connection_manager.remove_user_task(session_id, user_id, task_id)
            
            # Remove from task queue service
            task_queue_service._untrack_task(task_id)
            
            # Send user status update to frontend via Redis
            try:
                import redis.asyncio as redis
                redis_client = redis.Redis(host='redis', port=6379, db=0, decode_responses=True)
                
                status_update = {
                    "type": "user_status_update",
                    "data": {
                        "user_id": user_id,
                        "session_id": session_id,
                        "is_busy": False,
                        "active_tasks": 0,
                        "can_submit_new": True,
                        "message": "Ready for new requests (previous task failed)"
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
                
                # Publish to Redis so main server can receive it
                await redis_client.publish("user_status_updates", json.dumps(status_update))
                logger.info(f"Published user status update to Redis for user {user_id} after task failure")
                
                await redis_client.close()
            except Exception as e:
                logger.error(f"Failed to send user status update via Redis after task failure: {e}")
            
            logger.info(f"Cleared user busy state for user {user_id} after task {task_id} failure")
            
            return {
                'status': 'error',
                'task_id': task_id,
                'error': str(e),
                'processing_time': processing_time
            }
    
    async def _process_user_feedback(
        self, 
        session_id: str, 
        user_id: str, 
        data: Dict[str, Any], 
        task_id: str,
        jwt_token: str = None
    ) -> Dict[str, Any]:
        """Process user feedback with streaming responses."""
        try:
            feedback = data.get('feedback', '')
            attached_files = data.get('attached_files', [])
            
            print(f"🔄 Processing user feedback for session {session_id}, user {user_id}")
            print(f"📝 Feedback text: {feedback[:100]}...")
            print(f"📎 Attached files: {len(attached_files)}")
            logger.info(f"Processing user feedback for session {session_id}, user {user_id}")
            
            # Check if session already exists before initializing
            print(f"🔍 Checking if session {session_id} already exists...")
            try:
                # Check if session exists in database first
                if self.agent_service.session_manager.session_exists(session_id, user_id):
                    print(f"✅ Session {session_id} already exists in database, loading...")
                    session_data = await self.agent_service.session_manager.load_session(session_id, user_id)
                    if session_data:
                        # Load existing session data into memory
                        container_data = session_data.get("latest_result", {})
                        self.agent_service.session_data[session_id] = container_data
                        print(f"✅ Session {session_id} loaded successfully from database")
                    else:
                        print(f"⚠️ Session exists but couldn't load data, initializing...")
                        await self.agent_service.init(session_id, user_id, jwt_token=jwt_token)
                else:
                    print(f"🔧 Session {session_id} doesn't exist, initializing...")
                    await self.agent_service.init(session_id, user_id, jwt_token=jwt_token)
                    print(f"✅ Session {session_id} initialized successfully in Celery worker")
            except Exception as init_error:
                print(f"⚠️ Session initialization failed: {init_error}")
                # Continue anyway, the session might already exist in the database
            
            # Process with streaming
            print(f"🤖 Calling agent service send_feedback method...")
            logger.info(f"Calling agent service send_feedback method for task {task_id}")
            
            response_count = 0
            async for response in self.agent_service.send_feedback(
                session_id=session_id,
                feedback=feedback,
                attached_files=attached_files,
                user_id=user_id
            ):
                response_count += 1
                print(f"📨 Received response #{response_count} from agent service")
                logger.info(f"Received response #{response_count} from agent service for task {task_id}")
                # Send streaming response to user
                await self._send_streaming_response(session_id, user_id, response, task_id)
            
            return {
                'type': 'user_feedback',
                'response_count': response_count,
                'feedback_length': len(feedback),
                'attached_files_count': len(attached_files)
            }
            
        except Exception as e:
            logger.error(f"Error processing user feedback: {e}")
            raise
    
    async def _process_chat_message(
        self, 
        session_id: str, 
        user_id: str, 
        data: Dict[str, Any], 
        task_id: str,
        jwt_token: str = None
    ) -> Dict[str, Any]:
        """Process chat message with streaming responses."""
        try:
            message = data.get('message', '')
            attached_files = data.get('attached_files', [])
            
            logger.info(f"Processing chat message for session {session_id}, user {user_id}")
            
            # Check if session already exists before initializing
            print(f"🔍 Checking if session {session_id} already exists for chat...")
            try:
                # Check if session exists in database first
                if self.agent_service.session_manager.session_exists(session_id, user_id):
                    print(f"✅ Session {session_id} already exists in database, loading...")
                    session_data = await self.agent_service.session_manager.load_session(session_id, user_id)
                    if session_data:
                        # Load existing session data into memory
                        container_data = session_data.get("latest_result", {})
                        self.agent_service.session_data[session_id] = container_data
                        print(f"✅ Session {session_id} loaded successfully from database for chat")
                    else:
                        print(f"⚠️ Session exists but couldn't load data, initializing...")
                        await self.agent_service.init(session_id, user_id, jwt_token=jwt_token)
                else:
                    print(f"🔧 Session {session_id} doesn't exist, initializing...")
                    await self.agent_service.init(session_id, user_id, jwt_token=jwt_token)
                    print(f"✅ Session {session_id} initialized successfully in Celery worker for chat")
            except Exception as init_error:
                print(f"⚠️ Session initialization failed: {init_error}")
                # Continue anyway, the session might already exist in the database
            
            # Process with streaming
            response_count = 0
            async for response in self.agent_service.send_chat_message(
                session_id=session_id,
                message=message,
                attached_files=attached_files,
                user_id=user_id
            ):
                # Send streaming response to user
                await self._send_streaming_response(session_id, user_id, response, task_id)
                response_count += 1
            
            return {
                'type': 'chat_message',
                'response_count': response_count,
                'message_length': len(message),
                'attached_files_count': len(attached_files)
            }
            
        except Exception as e:
            logger.error(f"Error processing chat message: {e}")
            raise
    
    async def _process_file_upload(
        self, 
        session_id: str, 
        user_id: str, 
        data: Dict[str, Any], 
        task_id: str,
        jwt_token: str = None
    ) -> Dict[str, Any]:
        """Process file upload and analysis."""
        try:
            files = data.get('files', [])
            
            logger.info(f"Processing file upload for session {session_id}, user {user_id}")
            
            # Check if session already exists before initializing
            print(f"🔍 Checking if session {session_id} already exists for file upload...")
            try:
                # Check if session exists in database first
                if self.agent_service.session_manager.session_exists(session_id, user_id):
                    print(f"✅ Session {session_id} already exists in database, loading...")
                    session_data = await self.agent_service.session_manager.load_session(session_id, user_id)
                    if session_data:
                        # Load existing session data into memory
                        container_data = session_data.get("latest_result", {})
                        self.agent_service.session_data[session_id] = container_data
                        print(f"✅ Session {session_id} loaded successfully from database for file upload")
                    else:
                        print(f"⚠️ Session exists but couldn't load data, initializing...")
                        await self.agent_service.init(session_id, user_id, jwt_token=jwt_token)
                else:
                    print(f"🔧 Session {session_id} doesn't exist, initializing...")
                    await self.agent_service.init(session_id, user_id, jwt_token=jwt_token)
                    print(f"✅ Session {session_id} initialized successfully in Celery worker for file upload")
            except Exception as init_error:
                print(f"⚠️ Session initialization failed: {init_error}")
                # Continue anyway, the session might already exist in the database
            
            # Process files (placeholder implementation)
            processed_files = []
            for file_data in files:
                # Process individual file
                processed_file = await self._process_single_file(file_data)
                processed_files.append(processed_file)
            
            # Send processing result
            result_message = Message.new(
                MessageType.FILE_PROCESSED,
                {
                    'files': processed_files,
                    'message': f'Processed {len(processed_files)} files'
                },
                session_id=session_id
            ).to_dict()
            
            await self._send_streaming_response(session_id, user_id, result_message, task_id)
            
            return {
                'type': 'file_upload',
                'processed_files_count': len(processed_files),
                'files': processed_files
            }
            
        except Exception as e:
            logger.error(f"Error processing file upload: {e}")
            raise
    
    async def _process_single_file(self, file_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process a single uploaded file."""
        try:
            file_name = file_data.get('name', 'unknown')
            file_type = file_data.get('type', 'unknown')
            file_size = file_data.get('size', 0)
            
            # Placeholder file processing logic
            # In real implementation, this would analyze the file content
            
            return {
                'name': file_name,
                'type': file_type,
                'size': file_size,
                'status': 'processed',
                'analysis': f'File {file_name} processed successfully'
            }
            
        except Exception as e:
            logger.error(f"Error processing single file: {e}")
            return {
                'name': file_data.get('name', 'unknown'),
                'status': 'error',
                'error': str(e)
            }
    
    async def _send_streaming_response(
        self, 
        session_id: str, 
        user_id: str, 
        response: Dict[str, Any], 
        task_id: str
    ):
        """Send streaming response to user."""
        try:
            # Add task context to response
            response['task_id'] = task_id
            response['timestamp'] = datetime.utcnow().isoformat()
            
            # Send via WebSocket through connection manager
            logger.info(f"Sending streaming response for task {task_id}: {response.get('type', 'unknown')}")
            
            # Send the response to the user
            success = await self.connection_manager.send_to_user(session_id, user_id, response)
            if not success:
                logger.warning(f"Failed to send streaming response for task {task_id} to user {user_id}")
                # If direct sending fails, try to send via task queue
                await self._send_response_via_queue(session_id, user_id, response, task_id)
            
        except Exception as e:
            logger.error(f"Error sending streaming response: {e}")
            # Fallback to queue-based sending
            try:
                await self._send_response_via_queue(session_id, user_id, response, task_id)
            except Exception as queue_error:
                logger.error(f"Error sending response via queue: {queue_error}")
    
    async def _send_response_via_queue(
        self, 
        session_id: str, 
        user_id: str, 
        response: Dict[str, Any], 
        task_id: str
    ):
        """Send response via Redis pub/sub as fallback."""
        try:
            import redis.asyncio as redis
            
            # Create Redis client
            redis_client = redis.from_url("redis://redis:6379/0", decode_responses=True)
            
            # Create response message
            response_message = {
                'type': 'websocket_response',
                'session_id': session_id,
                'user_id': user_id,
                'response': response,
                'task_id': task_id,
                'timestamp': datetime.utcnow().isoformat()
            }
            
            # Publish to Redis channel
            await redis_client.publish('websocket_responses', json.dumps(response_message))
            await redis_client.close()
            
            logger.info(f"Sent response via Redis for task {task_id}")
            
        except Exception as e:
            logger.error(f"Error sending response via Redis: {e}")
    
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
            
            # Send notification
            await self._send_streaming_response(session_id, user_id, notification, data.get('task_id'))
            
        except Exception as e:
            logger.error(f"Error sending task notification: {e}")
    
    def _update_stats(self, success: bool, processing_time: float):
        """Update processing statistics."""
        self.processing_stats['total_processed'] += 1
        
        if success:
            self.processing_stats['successful_tasks'] += 1
        else:
            self.processing_stats['failed_tasks'] += 1
        
        # Update average processing time
        total = self.processing_stats['total_processed']
        current_avg = self.processing_stats['avg_processing_time']
        self.processing_stats['avg_processing_time'] = (
            (current_avg * (total - 1) + processing_time) / total
        )
    
    def get_processing_stats(self) -> Dict[str, Any]:
        """Get current processing statistics."""
        return self.processing_stats.copy()
    
    async def health_check(self) -> Dict[str, Any]:
        """Perform health check for the worker service."""
        try:
            # Check if agent service is responsive
            agent_health = True  # Placeholder - would check actual agent service health
            
            # Get queue status
            queue_status = await self.task_queue.get_queue_status()
            
            return {
                'status': 'healthy' if agent_health else 'unhealthy',
                'agent_service': agent_health,
                'queue_status': queue_status,
                'processing_stats': self.get_processing_stats(),
                'timestamp': datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return {
                'status': 'unhealthy',
                'error': str(e),
                'timestamp': datetime.utcnow().isoformat()
            }


# Global worker service instance
ai_worker_service = AIWorkerService()


# Celery task definitions
@celery_app.task(bind=True, name='process_ai_request')
def process_ai_request_task(self, task_payload: Dict[str, Any]):
    """Celery task for processing AI requests."""
    try:
        # Use asyncio.run for proper async handling
        result = asyncio.run(
            ai_worker_service.process_ai_request(task_payload)
        )
        return result
            
    except Exception as e:
        logger.error(f"Celery task failed: {e}")
        raise self.retry(exc=e, countdown=60, max_retries=3)


@celery_app.task(name='cleanup_expired_sessions')
def cleanup_expired_sessions():
    """Periodic task to clean up expired sessions."""
    try:
        result = asyncio.run(
            task_queue_service.cleanup_completed_tasks()
        )
        return result
            
    except Exception as e:
        logger.error(f"Cleanup task failed: {e}")
        return {'error': str(e)}


@celery_app.task(name='health_check')
def health_check_task():
    """Periodic health check task."""
    try:
        result = asyncio.run(
            ai_worker_service.health_check()
        )
        return result
            
    except Exception as e:
        logger.error(f"Health check task failed: {e}")
        return {'error': str(e)}
