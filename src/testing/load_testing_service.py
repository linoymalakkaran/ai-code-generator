"""
Load Testing Service for concurrent user simulation and performance testing.
"""
import sys
import os
import asyncio
import logging
import time
import json
import uuid
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
import aiohttp
import websockets
from concurrent.futures import ThreadPoolExecutor

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

logger = logging.getLogger(__name__)


@dataclass
class LoadTestMetrics:
    """Metrics collected during load testing."""
    test_id: str
    start_time: datetime
    end_time: Optional[datetime] = None
    total_users: int = 0
    successful_connections: int = 0
    failed_connections: int = 0
    total_messages_sent: int = 0
    total_messages_received: int = 0
    total_tasks_queued: int = 0
    total_tasks_completed: int = 0
    total_tasks_failed: int = 0
    avg_response_time: float = 0.0
    max_response_time: float = 0.0
    min_response_time: float = float('inf')
    error_count: int = 0
    connection_errors: int = 0
    message_errors: int = 0
    task_errors: int = 0
    queue_wait_times: List[float] = None
    processing_times: List[float] = None
    errors: List[Dict[str, Any]] = None

    def __post_init__(self):
        if self.queue_wait_times is None:
            self.queue_wait_times = []
        if self.processing_times is None:
            self.processing_times = []
        if self.errors is None:
            self.errors = []


@dataclass
class UserSession:
    """Represents a simulated user session."""
    user_id: str
    session_id: str
    websocket: Optional[websockets.WebSocketClientProtocol] = None
    connected: bool = False
    messages_sent: int = 0
    messages_received: int = 0
    tasks_queued: int = 0
    tasks_completed: int = 0
    tasks_failed: int = 0
    response_times: List[float] = None
    errors: List[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None

    def __post_init__(self):
        if self.response_times is None:
            self.response_times = []
        if self.errors is None:
            self.errors = []


class LoadTestingService:
    """Service for conducting load tests on the concurrent AI system."""
    
    def __init__(self, base_url: str = "http://localhost:8000", ws_url: str = "ws://localhost:8000/ws"):
        self.base_url = base_url
        self.ws_url = ws_url
        self.active_sessions: Dict[str, UserSession] = {}
        self.metrics = LoadTestMetrics(
            test_id=str(uuid.uuid4()),
            start_time=datetime.utcnow()
        )
        self.test_running = False
        self.executor = ThreadPoolExecutor(max_workers=100)
    
    async def run_load_test(
        self,
        num_users: int,
        duration_seconds: int,
        messages_per_user: int = 10,
        message_interval: float = 2.0,
        test_scenarios: List[str] = None
    ) -> LoadTestMetrics:
        """
        Run a comprehensive load test with multiple concurrent users.
        
        Args:
            num_users: Number of concurrent users to simulate
            duration_seconds: How long to run the test
            messages_per_user: Number of messages each user should send
            message_interval: Interval between messages (seconds)
            test_scenarios: List of test scenarios to run
            
        Returns:
            LoadTestMetrics with test results
        """
        if self.test_running:
            raise RuntimeError("Load test is already running")
        
        self.test_running = True
        self.metrics = LoadTestMetrics(
            test_id=str(uuid.uuid4()),
            start_time=datetime.utcnow(),
            total_users=num_users
        )
        
        logger.info(f"Starting load test with {num_users} users for {duration_seconds} seconds")
        
        try:
            # Create user sessions
            user_tasks = []
            for i in range(num_users):
                user_id = f"load_test_user_{i}"
                session_id = f"load_test_session_{i}"
                user_session = UserSession(user_id=user_id, session_id=session_id)
                self.active_sessions[user_id] = user_session
                
                # Create task for this user
                task = asyncio.create_task(
                    self._simulate_user_session(
                        user_session, messages_per_user, message_interval, test_scenarios
                    )
                )
                user_tasks.append(task)
            
            # Run test for specified duration
            await asyncio.sleep(duration_seconds)
            
            # Stop all user sessions
            logger.info("Stopping load test...")
            for task in user_tasks:
                task.cancel()
            
            # Wait for all tasks to complete
            await asyncio.gather(*user_tasks, return_exceptions=True)
            
            # Calculate final metrics
            await self._calculate_final_metrics()
            
            logger.info(f"Load test completed. Results: {self.metrics}")
            return self.metrics
            
        except Exception as e:
            logger.error(f"Load test failed: {e}")
            self.metrics.errors.append({
                "type": "test_failure",
                "message": str(e),
                "timestamp": datetime.utcnow().isoformat()
            })
            raise
        finally:
            self.test_running = False
            await self._cleanup_sessions()
    
    async def _simulate_user_session(
        self,
        user_session: UserSession,
        messages_per_user: int,
        message_interval: float,
        test_scenarios: List[str]
    ):
        """Simulate a single user session."""
        try:
            user_session.start_time = datetime.utcnow()
            
            # Connect to WebSocket
            await self._connect_user(user_session)
            
            if not user_session.connected:
                self.metrics.failed_connections += 1
                return
            
            self.metrics.successful_connections += 1
            
            # Send messages based on test scenarios
            for i in range(messages_per_user):
                if not self.test_running:
                    break
                
                # Select test scenario
                scenario = self._select_test_scenario(test_scenarios, i)
                
                # Send message
                await self._send_test_message(user_session, scenario, i)
                
                # Wait before next message
                if i < messages_per_user - 1:
                    await asyncio.sleep(message_interval)
            
            # Wait for remaining responses
            await asyncio.sleep(5)
            
        except asyncio.CancelledError:
            logger.info(f"User session {user_session.user_id} cancelled")
        except Exception as e:
            logger.error(f"Error in user session {user_session.user_id}: {e}")
            user_session.errors.append(str(e))
            self.metrics.errors.append({
                "user_id": user_session.user_id,
                "type": "session_error",
                "message": str(e),
                "timestamp": datetime.utcnow().isoformat()
            })
        finally:
            user_session.end_time = datetime.utcnow()
            await self._disconnect_user(user_session)
    
    async def _connect_user(self, user_session: UserSession):
        """Connect a user to the WebSocket."""
        try:
            # Create WebSocket connection
            ws_url = f"{self.ws_url}/{user_session.session_id}?token=test_token&user_id={user_session.user_id}"
            
            user_session.websocket = await websockets.connect(ws_url)
            user_session.connected = True
            
            # Send INIT message
            init_message = {
                "type": "init",
                "data": {
                    "user_id": user_session.user_id,
                    "jwt_token": "test_token"
                }
            }
            
            await user_session.websocket.send(json.dumps(init_message))
            
            # Wait for INIT response
            response = await asyncio.wait_for(user_session.websocket.recv(), timeout=10.0)
            response_data = json.loads(response)
            
            if response_data.get("type") == "init":
                logger.info(f"User {user_session.user_id} connected successfully")
            else:
                logger.warning(f"Unexpected INIT response for user {user_session.user_id}: {response_data}")
            
        except Exception as e:
            logger.error(f"Failed to connect user {user_session.user_id}: {e}")
            user_session.connected = False
            self.metrics.connection_errors += 1
    
    async def _disconnect_user(self, user_session: UserSession):
        """Disconnect a user from the WebSocket."""
        try:
            if user_session.websocket and not user_session.websocket.closed:
                await user_session.websocket.close()
            user_session.connected = False
        except Exception as e:
            logger.error(f"Error disconnecting user {user_session.user_id}: {e}")
    
    def _select_test_scenario(self, test_scenarios: List[str], message_index: int) -> str:
        """Select a test scenario based on the message index."""
        if not test_scenarios:
            # Default scenarios
            scenarios = ["user_feedback", "chat_message", "file_upload", "code_generation"]
        else:
            scenarios = test_scenarios
        
        return scenarios[message_index % len(scenarios)]
    
    async def _send_test_message(self, user_session: UserSession, scenario: str, message_index: int):
        """Send a test message based on the scenario."""
        try:
            start_time = time.time()
            
            if scenario == "user_feedback":
                message = {
                    "type": "user",
                    "data": {
                        "text": f"Load test feedback message {message_index} from user {user_session.user_id}",
                        "user_id": user_session.user_id,
                        "attachedFiles": []
                    }
                }
            elif scenario == "chat_message":
                message = {
                    "type": "chat_mode",
                    "data": {
                        "text": f"Load test chat message {message_index} from user {user_session.user_id}",
                        "user_id": user_session.user_id,
                        "attachedFiles": []
                    }
                }
            elif scenario == "file_upload":
                message = {
                    "type": "user",
                    "data": {
                        "text": f"Please process this file upload for message {message_index}",
                        "user_id": user_session.user_id,
                        "attachedFiles": [{
                            "name": f"test_file_{message_index}.txt",
                            "type": "text/plain",
                            "size": 100,
                            "data": "This is a test file for load testing"
                        }]
                    }
                }
            elif scenario == "code_generation":
                message = {
                    "type": "user",
                    "data": {
                        "text": f"Generate a simple React component for message {message_index}",
                        "user_id": user_session.user_id,
                        "attachedFiles": []
                    }
                }
            else:
                # Default to user feedback
                message = {
                    "type": "user",
                    "data": {
                        "text": f"Load test message {message_index} from user {user_session.user_id}",
                        "user_id": user_session.user_id,
                        "attachedFiles": []
                    }
                }
            
            # Send message
            await user_session.websocket.send(json.dumps(message))
            user_session.messages_sent += 1
            self.metrics.total_messages_sent += 1
            
            # Wait for responses
            await self._wait_for_responses(user_session, start_time, scenario)
            
        except Exception as e:
            logger.error(f"Error sending message for user {user_session.user_id}: {e}")
            user_session.errors.append(str(e))
            self.metrics.message_errors += 1
    
    async def _wait_for_responses(self, user_session: UserSession, start_time: float, scenario: str):
        """Wait for and process responses from the server."""
        try:
            response_count = 0
            max_responses = 10  # Limit responses to prevent infinite waiting
            timeout = 30.0  # 30 second timeout
            
            while response_count < max_responses:
                try:
                    # Wait for response with timeout
                    response = await asyncio.wait_for(
                        user_session.websocket.recv(), 
                        timeout=timeout
                    )
                    
                    response_data = json.loads(response)
                    user_session.messages_received += 1
                    self.metrics.total_messages_received += 1
                    response_count += 1
                    
                    # Calculate response time
                    response_time = time.time() - start_time
                    user_session.response_times.append(response_time)
                    
                    # Update metrics
                    self.metrics.avg_response_time = (
                        (self.metrics.avg_response_time * (self.metrics.total_messages_received - 1) + response_time) /
                        self.metrics.total_messages_received
                    )
                    self.metrics.max_response_time = max(self.metrics.max_response_time, response_time)
                    self.metrics.min_response_time = min(self.metrics.min_response_time, response_time)
                    
                    # Handle different response types
                    response_type = response_data.get("type")
                    
                    if response_type == "task_queued":
                        user_session.tasks_queued += 1
                        self.metrics.total_tasks_queued += 1
                        
                        # Record queue wait time if available
                        queue_position = response_data.get("data", {}).get("queue_position")
                        if queue_position:
                            self.metrics.queue_wait_times.append(queue_position)
                    
                    elif response_type == "task_completed":
                        user_session.tasks_completed += 1
                        self.metrics.total_tasks_completed += 1
                        
                        # Record processing time
                        processing_time = response_data.get("data", {}).get("processing_time")
                        if processing_time:
                            self.metrics.processing_times.append(processing_time)
                    
                    elif response_type == "task_failed":
                        user_session.tasks_failed += 1
                        self.metrics.total_tasks_failed += 1
                        self.metrics.task_errors += 1
                    
                    elif response_type in ["agent_final", "chat_response", "update_completed"]:
                        # Task completed successfully
                        user_session.tasks_completed += 1
                        self.metrics.total_tasks_completed += 1
                        break  # End of conversation
                    
                    elif response_type == "error":
                        self.metrics.error_count += 1
                        user_session.errors.append(response_data.get("data", {}).get("message", "Unknown error"))
                    
                except asyncio.TimeoutError:
                    logger.warning(f"Timeout waiting for response from user {user_session.user_id}")
                    break
                except websockets.exceptions.ConnectionClosed:
                    logger.warning(f"Connection closed for user {user_session.user_id}")
                    break
                    
        except Exception as e:
            logger.error(f"Error waiting for responses from user {user_session.user_id}: {e}")
            user_session.errors.append(str(e))
    
    async def _calculate_final_metrics(self):
        """Calculate final metrics from all user sessions."""
        self.metrics.end_time = datetime.utcnow()
        
        # Aggregate metrics from all user sessions
        total_response_times = []
        total_errors = []
        
        for user_session in self.active_sessions.values():
            total_response_times.extend(user_session.response_times)
            total_errors.extend(user_session.errors)
        
        # Calculate averages
        if total_response_times:
            self.metrics.avg_response_time = sum(total_response_times) / len(total_response_times)
            self.metrics.max_response_time = max(total_response_times)
            self.metrics.min_response_time = min(total_response_times)
        
        # Calculate success rates
        total_operations = self.metrics.total_messages_sent
        if total_operations > 0:
            self.metrics.success_rate = (self.metrics.total_tasks_completed / total_operations) * 100
            self.metrics.error_rate = (self.metrics.error_count / total_operations) * 100
        
        # Calculate throughput
        test_duration = (self.metrics.end_time - self.metrics.start_time).total_seconds()
        if test_duration > 0:
            self.metrics.throughput = self.metrics.total_messages_sent / test_duration
            self.metrics.avg_queue_wait_time = (
                sum(self.metrics.queue_wait_times) / len(self.metrics.queue_wait_times)
                if self.metrics.queue_wait_times else 0
            )
            self.metrics.avg_processing_time = (
                sum(self.metrics.processing_times) / len(self.metrics.processing_times)
                if self.metrics.processing_times else 0
            )
    
    async def _cleanup_sessions(self):
        """Clean up all user sessions."""
        cleanup_tasks = []
        for user_session in self.active_sessions.values():
            if user_session.connected:
                cleanup_tasks.append(self._disconnect_user(user_session))
        
        if cleanup_tasks:
            await asyncio.gather(*cleanup_tasks, return_exceptions=True)
        
        self.active_sessions.clear()
    
    async def run_stress_test(
        self,
        max_users: int = 100,
        ramp_up_duration: int = 60,
        hold_duration: int = 120,
        ramp_down_duration: int = 60
    ) -> LoadTestMetrics:
        """
        Run a stress test with gradual user ramp-up and ramp-down.
        
        Args:
            max_users: Maximum number of concurrent users
            ramp_up_duration: Time to ramp up to max users (seconds)
            hold_duration: Time to hold at max users (seconds)
            ramp_down_duration: Time to ramp down to 0 users (seconds)
            
        Returns:
            LoadTestMetrics with test results
        """
        logger.info(f"Starting stress test: {max_users} users over {ramp_up_duration + hold_duration + ramp_down_duration} seconds")
        
        # Phase 1: Ramp up
        logger.info("Phase 1: Ramping up users...")
        ramp_up_interval = ramp_up_duration / max_users
        user_tasks = []
        
        for i in range(max_users):
            user_id = f"stress_test_user_{i}"
            session_id = f"stress_test_session_{i}"
            user_session = UserSession(user_id=user_id, session_id=session_id)
            self.active_sessions[user_id] = user_session
            
            task = asyncio.create_task(
                self._simulate_user_session(user_session, 50, 1.0, ["user_feedback", "chat_message"])
            )
            user_tasks.append(task)
            
            await asyncio.sleep(ramp_up_interval)
        
        # Phase 2: Hold
        logger.info("Phase 2: Holding at max users...")
        await asyncio.sleep(hold_duration)
        
        # Phase 3: Ramp down
        logger.info("Phase 3: Ramping down users...")
        for task in user_tasks:
            task.cancel()
        
        await asyncio.gather(*user_tasks, return_exceptions=True)
        await asyncio.sleep(ramp_down_duration)
        
        # Calculate final metrics
        await self._calculate_final_metrics()
        
        logger.info("Stress test completed")
        return self.metrics
    
    def generate_test_report(self, metrics: LoadTestMetrics) -> Dict[str, Any]:
        """Generate a comprehensive test report."""
        test_duration = (metrics.end_time - metrics.start_time).total_seconds() if metrics.end_time else 0
        
        report = {
            "test_summary": {
                "test_id": metrics.test_id,
                "duration_seconds": test_duration,
                "total_users": metrics.total_users,
                "successful_connections": metrics.successful_connections,
                "failed_connections": metrics.failed_connections,
                "connection_success_rate": (metrics.successful_connections / metrics.total_users * 100) if metrics.total_users > 0 else 0
            },
            "message_metrics": {
                "total_messages_sent": metrics.total_messages_sent,
                "total_messages_received": metrics.total_messages_received,
                "message_success_rate": (metrics.total_messages_received / metrics.total_messages_sent * 100) if metrics.total_messages_sent > 0 else 0,
                "throughput": metrics.throughput if hasattr(metrics, 'throughput') else 0
            },
            "task_metrics": {
                "total_tasks_queued": metrics.total_tasks_queued,
                "total_tasks_completed": metrics.total_tasks_completed,
                "total_tasks_failed": metrics.total_tasks_failed,
                "task_success_rate": (metrics.total_tasks_completed / metrics.total_tasks_queued * 100) if metrics.total_tasks_queued > 0 else 0,
                "avg_queue_wait_time": metrics.avg_queue_wait_time if hasattr(metrics, 'avg_queue_wait_time') else 0,
                "avg_processing_time": metrics.avg_processing_time if hasattr(metrics, 'avg_processing_time') else 0
            },
            "performance_metrics": {
                "avg_response_time": metrics.avg_response_time,
                "max_response_time": metrics.max_response_time,
                "min_response_time": metrics.min_response_time if metrics.min_response_time != float('inf') else 0,
                "error_count": metrics.error_count,
                "error_rate": metrics.error_rate if hasattr(metrics, 'error_rate') else 0
            },
            "error_analysis": {
                "total_errors": len(metrics.errors),
                "connection_errors": metrics.connection_errors,
                "message_errors": metrics.message_errors,
                "task_errors": metrics.task_errors,
                "error_details": metrics.errors[:10]  # Show first 10 errors
            },
            "recommendations": self._generate_recommendations(metrics)
        }
        
        return report
    
    def _generate_recommendations(self, metrics: LoadTestMetrics) -> List[str]:
        """Generate performance recommendations based on test results."""
        recommendations = []
        
        # Connection success rate
        connection_rate = (metrics.successful_connections / metrics.total_users * 100) if metrics.total_users > 0 else 0
        if connection_rate < 95:
            recommendations.append(f"Connection success rate is {connection_rate:.1f}%. Consider increasing server capacity or connection limits.")
        
        # Response time
        if metrics.avg_response_time > 5.0:
            recommendations.append(f"Average response time is {metrics.avg_response_time:.2f}s. Consider optimizing AI processing or increasing worker capacity.")
        
        # Task success rate
        task_rate = (metrics.total_tasks_completed / metrics.total_tasks_queued * 100) if metrics.total_tasks_queued > 0 else 0
        if task_rate < 90:
            recommendations.append(f"Task success rate is {task_rate:.1f}%. Check worker health and queue processing.")
        
        # Error rate
        error_rate = (metrics.error_count / metrics.total_messages_sent * 100) if metrics.total_messages_sent > 0 else 0
        if error_rate > 5:
            recommendations.append(f"Error rate is {error_rate:.1f}%. Investigate error causes and improve error handling.")
        
        # Queue wait time
        if hasattr(metrics, 'avg_queue_wait_time') and metrics.avg_queue_wait_time > 10:
            recommendations.append(f"Average queue wait time is {metrics.avg_queue_wait_time:.1f}s. Consider adding more workers or optimizing queue processing.")
        
        if not recommendations:
            recommendations.append("System performance is within acceptable limits. No immediate optimizations needed.")
        
        return recommendations


# Global instance
load_testing_service = LoadTestingService()
