"""
Enhanced Error Handling Service for comprehensive error management and recovery.
"""
import sys
import os
import asyncio
import logging
import time
import traceback
import json
from typing import Dict, List, Any, Optional, Callable, Union
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum
import redis.asyncio as redis

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

logger = logging.getLogger(__name__)


class ErrorSeverity(Enum):
    """Error severity levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ErrorCategory(Enum):
    """Error categories for classification."""
    CONNECTION = "connection"
    AUTHENTICATION = "authentication"
    AUTHORIZATION = "authorization"
    VALIDATION = "validation"
    PROCESSING = "processing"
    RESOURCE = "resource"
    NETWORK = "network"
    DATABASE = "database"
    EXTERNAL_API = "external_api"
    SYSTEM = "system"
    UNKNOWN = "unknown"


@dataclass
class ErrorContext:
    """Context information for an error."""
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    task_id: Optional[str] = None
    request_id: Optional[str] = None
    endpoint: Optional[str] = None
    method: Optional[str] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    additional_data: Optional[Dict[str, Any]] = None


@dataclass
class ErrorRecord:
    """Record of an error occurrence."""
    error_id: str
    timestamp: datetime
    error_type: str
    error_message: str
    error_category: ErrorCategory
    severity: ErrorSeverity
    context: ErrorContext
    stack_trace: Optional[str] = None
    resolved: bool = False
    resolution_notes: Optional[str] = None
    retry_count: int = 0
    max_retries: int = 3
    next_retry_at: Optional[datetime] = None


@dataclass
class RecoveryAction:
    """Recovery action to be taken for an error."""
    action_id: str
    error_id: str
    action_type: str
    parameters: Dict[str, Any]
    executed: bool = False
    executed_at: Optional[datetime] = None
    success: bool = False
    result: Optional[Dict[str, Any]] = None


class EnhancedErrorHandlingService:
    """Enhanced error handling service with comprehensive error management."""
    
    def __init__(
        self,
        redis_url: str = "redis://localhost:6379/0",
        max_error_history: int = 10000,
        error_retention_days: int = 30
    ):
        self.redis_url = redis_url
        self.max_error_history = max_error_history
        self.error_retention_days = error_retention_days
        self.redis_client: Optional[redis.Redis] = None
        self.error_records: List[ErrorRecord] = []
        self.recovery_actions: List[RecoveryAction] = []
        self.error_handlers: Dict[str, Callable] = {}
        self.recovery_strategies: Dict[ErrorCategory, List[Callable]] = {}
        self.circuit_breakers: Dict[str, Dict[str, Any]] = {}
        self.alert_thresholds = {
            ErrorSeverity.CRITICAL: 1,
            ErrorSeverity.HIGH: 5,
            ErrorSeverity.MEDIUM: 20,
            ErrorSeverity.LOW: 100
        }
        self.alert_counts: Dict[ErrorSeverity, int] = {
            severity: 0 for severity in ErrorSeverity
        }
    
    async def initialize(self):
        """Initialize the error handling service."""
        try:
            # Initialize Redis client
            self.redis_client = redis.from_url(self.redis_url, decode_responses=True)
            await self.redis_client.ping()
            logger.info("Redis client initialized for error handling")
            
            # Register default error handlers
            self._register_default_handlers()
            
            # Register default recovery strategies
            self._register_default_recovery_strategies()
            
            # Start background cleanup task
            asyncio.create_task(self._cleanup_old_errors())
            
            logger.info("Enhanced error handling service initialized")
            
        except Exception as e:
            logger.error(f"Failed to initialize error handling service: {e}")
            raise
    
    def _register_default_handlers(self):
        """Register default error handlers."""
        self.error_handlers = {
            "connection_error": self._handle_connection_error,
            "authentication_error": self._handle_authentication_error,
            "authorization_error": self._handle_authorization_error,
            "validation_error": self._handle_validation_error,
            "processing_error": self._handle_processing_error,
            "resource_error": self._handle_resource_error,
            "network_error": self._handle_network_error,
            "database_error": self._handle_database_error,
            "external_api_error": self._handle_external_api_error,
            "system_error": self._handle_system_error
        }
    
    def _register_default_recovery_strategies(self):
        """Register default recovery strategies."""
        self.recovery_strategies = {
            ErrorCategory.CONNECTION: [
                self._recover_connection_retry,
                self._recover_connection_fallback
            ],
            ErrorCategory.AUTHENTICATION: [
                self._recover_authentication_refresh,
                self._recover_authentication_reauth
            ],
            ErrorCategory.PROCESSING: [
                self._recover_processing_retry,
                self._recover_processing_fallback
            ],
            ErrorCategory.RESOURCE: [
                self._recover_resource_cleanup,
                self._recover_resource_scale
            ],
            ErrorCategory.NETWORK: [
                self._recover_network_retry,
                self._recover_network_fallback
            ],
            ErrorCategory.DATABASE: [
                self._recover_database_retry,
                self._recover_database_fallback
            ],
            ErrorCategory.EXTERNAL_API: [
                self._recover_external_api_retry,
                self._recover_external_api_fallback
            ]
        }
    
    async def handle_error(
        self,
        error: Exception,
        context: ErrorContext,
        severity: ErrorSeverity = ErrorSeverity.MEDIUM,
        category: ErrorCategory = ErrorCategory.UNKNOWN,
        auto_recover: bool = True
    ) -> ErrorRecord:
        """
        Handle an error with comprehensive logging and recovery.
        
        Args:
            error: The exception that occurred
            context: Context information about the error
            severity: Severity level of the error
            category: Category of the error
            auto_recover: Whether to attempt automatic recovery
            
        Returns:
            ErrorRecord with details about the error
        """
        try:
            # Create error record
            error_record = ErrorRecord(
                error_id=f"error_{int(time.time())}_{hash(str(error)) % 10000}",
                timestamp=datetime.utcnow(),
                error_type=type(error).__name__,
                error_message=str(error),
                error_category=category,
                severity=severity,
                context=context,
                stack_trace=traceback.format_exc()
            )
            
            # Store error record
            await self._store_error_record(error_record)
            
            # Log error
            await self._log_error(error_record)
            
            # Update alert counts
            self.alert_counts[severity] += 1
            
            # Check for alerts
            await self._check_error_alerts(error_record)
            
            # Attempt recovery if enabled
            if auto_recover:
                await self._attempt_recovery(error_record)
            
            # Update circuit breakers
            await self._update_circuit_breakers(error_record)
            
            return error_record
            
        except Exception as e:
            logger.error(f"Error in error handling: {e}")
            # Create a minimal error record as fallback
            return ErrorRecord(
                error_id=f"fallback_{int(time.time())}",
                timestamp=datetime.utcnow(),
                error_type=type(error).__name__,
                error_message=str(error),
                error_category=category,
                severity=severity,
                context=context
            )
    
    async def _store_error_record(self, error_record: ErrorRecord):
        """Store error record in Redis and local memory."""
        try:
            # Store in Redis
            if self.redis_client:
                error_key = f"error:{error_record.error_id}"
                error_data = asdict(error_record)
                error_data["timestamp"] = error_record.timestamp.isoformat()
                error_data["error_category"] = error_record.error_category.value
                error_data["severity"] = error_record.severity.value
                error_data["context"] = asdict(error_record.context)
                
                await self.redis_client.setex(
                    error_key,
                    self.error_retention_days * 24 * 3600,
                    json.dumps(error_data, default=str)
                )
            
            # Store in local memory
            self.error_records.append(error_record)
            
            # Keep only recent records in memory
            if len(self.error_records) > self.max_error_history:
                self.error_records = self.error_records[-self.max_error_history:]
                
        except Exception as e:
            logger.error(f"Error storing error record: {e}")
    
    async def _log_error(self, error_record: ErrorRecord):
        """Log error with appropriate level based on severity."""
        log_message = f"Error {error_record.error_id}: {error_record.error_message}"
        
        if error_record.context.user_id:
            log_message += f" (User: {error_record.context.user_id})"
        if error_record.context.session_id:
            log_message += f" (Session: {error_record.context.session_id})"
        if error_record.context.task_id:
            log_message += f" (Task: {error_record.context.task_id})"
        
        if error_record.severity == ErrorSeverity.CRITICAL:
            logger.critical(log_message)
        elif error_record.severity == ErrorSeverity.HIGH:
            logger.error(log_message)
        elif error_record.severity == ErrorSeverity.MEDIUM:
            logger.warning(log_message)
        else:
            logger.info(log_message)
        
        # Log stack trace for high severity errors
        if error_record.severity in [ErrorSeverity.HIGH, ErrorSeverity.CRITICAL]:
            logger.debug(f"Stack trace for {error_record.error_id}:\n{error_record.stack_trace}")
    
    async def _check_error_alerts(self, error_record: ErrorRecord):
        """Check if error thresholds are exceeded and send alerts."""
        try:
            severity = error_record.severity
            threshold = self.alert_thresholds.get(severity, 0)
            current_count = self.alert_counts[severity]
            
            if current_count >= threshold:
                await self._send_error_alert(error_record, current_count, threshold)
                
        except Exception as e:
            logger.error(f"Error checking error alerts: {e}")
    
    async def _send_error_alert(self, error_record: ErrorRecord, count: int, threshold: int):
        """Send error alert when thresholds are exceeded."""
        try:
            alert_message = (
                f"Error threshold exceeded for {error_record.severity.value} errors. "
                f"Current count: {count}, Threshold: {threshold}. "
                f"Latest error: {error_record.error_message}"
            )
            
            # Store alert in Redis
            if self.redis_client:
                alert_key = f"alert:error_threshold_{error_record.severity.value}_{int(time.time())}"
                alert_data = {
                    "type": "error_threshold",
                    "severity": error_record.severity.value,
                    "message": alert_message,
                    "error_count": count,
                    "threshold": threshold,
                    "timestamp": datetime.utcnow().isoformat()
                }
                await self.redis_client.setex(alert_key, 86400, json.dumps(alert_data))
            
            logger.critical(alert_message)
            
        except Exception as e:
            logger.error(f"Error sending error alert: {e}")
    
    async def _attempt_recovery(self, error_record: ErrorRecord):
        """Attempt to recover from the error using registered strategies."""
        try:
            category = error_record.error_category
            strategies = self.recovery_strategies.get(category, [])
            
            if not strategies:
                logger.info(f"No recovery strategies available for {category.value} errors")
                return
            
            for strategy in strategies:
                try:
                    recovery_action = await strategy(error_record)
                    if recovery_action:
                        self.recovery_actions.append(recovery_action)
                        logger.info(f"Recovery action {recovery_action.action_id} created for error {error_record.error_id}")
                        
                        # Execute recovery action
                        await self._execute_recovery_action(recovery_action)
                        
                        # If recovery was successful, mark error as resolved
                        if recovery_action.success:
                            error_record.resolved = True
                            error_record.resolution_notes = f"Recovered via {recovery_action.action_type}"
                            await self._store_error_record(error_record)
                            break
                            
                except Exception as e:
                    logger.error(f"Error in recovery strategy {strategy.__name__}: {e}")
                    continue
                    
        except Exception as e:
            logger.error(f"Error attempting recovery: {e}")
    
    async def _execute_recovery_action(self, recovery_action: RecoveryAction):
        """Execute a recovery action."""
        try:
            recovery_action.executed = True
            recovery_action.executed_at = datetime.utcnow()
            
            # Execute the recovery action based on type
            if recovery_action.action_type == "retry":
                recovery_action.result = await self._execute_retry_action(recovery_action)
            elif recovery_action.action_type == "fallback":
                recovery_action.result = await self._execute_fallback_action(recovery_action)
            elif recovery_action.action_type == "cleanup":
                recovery_action.result = await self._execute_cleanup_action(recovery_action)
            elif recovery_action.action_type == "scale":
                recovery_action.result = await self._execute_scale_action(recovery_action)
            else:
                recovery_action.result = {"status": "unknown_action_type"}
            
            recovery_action.success = recovery_action.result.get("status") == "success"
            
            logger.info(f"Recovery action {recovery_action.action_id} executed: {recovery_action.success}")
            
        except Exception as e:
            logger.error(f"Error executing recovery action {recovery_action.action_id}: {e}")
            recovery_action.success = False
            recovery_action.result = {"error": str(e)}
    
    async def _update_circuit_breakers(self, error_record: ErrorRecord):
        """Update circuit breakers based on error patterns."""
        try:
            # Create circuit breaker key based on error category and context
            circuit_key = f"{error_record.error_category.value}_{error_record.context.endpoint or 'default'}"
            
            if circuit_key not in self.circuit_breakers:
                self.circuit_breakers[circuit_key] = {
                    "failure_count": 0,
                    "last_failure": None,
                    "state": "closed",  # closed, open, half-open
                    "failure_threshold": 5,
                    "recovery_timeout": 120
                }
            
            circuit_breaker = self.circuit_breakers[circuit_key]
            circuit_breaker["failure_count"] += 1
            circuit_breaker["last_failure"] = error_record.timestamp
            
            # Open circuit breaker if threshold exceeded
            if (circuit_breaker["failure_count"] >= circuit_breaker["failure_threshold"] and
                circuit_breaker["state"] == "closed"):
                circuit_breaker["state"] = "open"
                logger.warning(f"Circuit breaker {circuit_key} opened due to {circuit_breaker['failure_count']} failures")
                
        except Exception as e:
            logger.error(f"Error updating circuit breakers: {e}")
    
    async def is_circuit_breaker_open(self, category: ErrorCategory, endpoint: str = None) -> bool:
        """Check if circuit breaker is open for a given category and endpoint."""
        try:
            circuit_key = f"{category.value}_{endpoint or 'default'}"
            circuit_breaker = self.circuit_breakers.get(circuit_key)
            
            if not circuit_breaker:
                return False
            
            if circuit_breaker["state"] == "open":
                # Check if recovery timeout has passed
                last_failure = circuit_breaker["last_failure"]
                if last_failure:
                    recovery_time = last_failure + timedelta(seconds=circuit_breaker["recovery_timeout"])
                    if datetime.utcnow() > recovery_time:
                        circuit_breaker["state"] = "half-open"
                        logger.info(f"Circuit breaker {circuit_key} moved to half-open state")
                        return False
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error checking circuit breaker: {e}")
            return False
    
    async def reset_circuit_breaker(self, category: ErrorCategory, endpoint: str = None):
        """Reset circuit breaker to closed state."""
        try:
            circuit_key = f"{category.value}_{endpoint or 'default'}"
            if circuit_key in self.circuit_breakers:
                self.circuit_breakers[circuit_key]["state"] = "closed"
                self.circuit_breakers[circuit_key]["failure_count"] = 0
                logger.info(f"Circuit breaker {circuit_key} reset to closed state")
                
        except Exception as e:
            logger.error(f"Error resetting circuit breaker: {e}")
    
    # Recovery Strategy Implementations
    async def _recover_connection_retry(self, error_record: ErrorRecord) -> Optional[RecoveryAction]:
        """Retry connection with exponential backoff."""
        if error_record.retry_count >= error_record.max_retries:
            return None
        
        return RecoveryAction(
            action_id=f"retry_{error_record.error_id}_{error_record.retry_count + 1}",
            error_id=error_record.error_id,
            action_type="retry",
            parameters={
                "retry_count": error_record.retry_count + 1,
                "backoff_seconds": 2 ** error_record.retry_count,
                "max_retries": error_record.max_retries
            }
        )
    
    async def _recover_connection_fallback(self, error_record: ErrorRecord) -> Optional[RecoveryAction]:
        """Fallback to alternative connection method."""
        return RecoveryAction(
            action_id=f"fallback_{error_record.error_id}",
            error_id=error_record.error_id,
            action_type="fallback",
            parameters={
                "fallback_method": "alternative_endpoint",
                "timeout": 60
            }
        )
    
    async def _recover_authentication_refresh(self, error_record: ErrorRecord) -> Optional[RecoveryAction]:
        """Refresh authentication token."""
        return RecoveryAction(
            action_id=f"auth_refresh_{error_record.error_id}",
            error_id=error_record.error_id,
            action_type="retry",
            parameters={
                "action": "refresh_token",
                "user_id": error_record.context.user_id
            }
        )
    
    async def _recover_authentication_reauth(self, error_record: ErrorRecord) -> Optional[RecoveryAction]:
        """Re-authenticate user."""
        return RecoveryAction(
            action_id=f"reauth_{error_record.error_id}",
            error_id=error_record.error_id,
            action_type="fallback",
            parameters={
                "action": "reauthenticate",
                "user_id": error_record.context.user_id
            }
        )
    
    async def _recover_processing_retry(self, error_record: ErrorRecord) -> Optional[RecoveryAction]:
        """Retry processing with different parameters."""
        return RecoveryAction(
            action_id=f"processing_retry_{error_record.error_id}",
            error_id=error_record.error_id,
            action_type="retry",
            parameters={
                "retry_count": error_record.retry_count + 1,
                "timeout": 60,
                "max_retries": 3
            }
        )
    
    async def _recover_processing_fallback(self, error_record: ErrorRecord) -> Optional[RecoveryAction]:
        """Fallback to simpler processing method."""
        return RecoveryAction(
            action_id=f"processing_fallback_{error_record.error_id}",
            error_id=error_record.error_id,
            action_type="fallback",
            parameters={
                "fallback_method": "simplified_processing",
                "timeout": 30
            }
        )
    
    async def _recover_resource_cleanup(self, error_record: ErrorRecord) -> Optional[RecoveryAction]:
        """Clean up resources and retry."""
        return RecoveryAction(
            action_id=f"cleanup_{error_record.error_id}",
            error_id=error_record.error_id,
            action_type="cleanup",
            parameters={
                "cleanup_type": "resource_cleanup",
                "session_id": error_record.context.session_id
            }
        )
    
    async def _recover_resource_scale(self, error_record: ErrorRecord) -> Optional[RecoveryAction]:
        """Scale resources to handle load."""
        return RecoveryAction(
            action_id=f"scale_{error_record.error_id}",
            error_id=error_record.error_id,
            action_type="scale",
            parameters={
                "scale_type": "horizontal",
                "target_instances": 2
            }
        )
    
    async def _recover_network_retry(self, error_record: ErrorRecord) -> Optional[RecoveryAction]:
        """Retry network operation with backoff."""
        return RecoveryAction(
            action_id=f"network_retry_{error_record.error_id}",
            error_id=error_record.error_id,
            action_type="retry",
            parameters={
                "retry_count": error_record.retry_count + 1,
                "backoff_seconds": 5,
                "max_retries": 3
            }
        )
    
    async def _recover_network_fallback(self, error_record: ErrorRecord) -> Optional[RecoveryAction]:
        """Fallback to alternative network endpoint."""
        return RecoveryAction(
            action_id=f"network_fallback_{error_record.error_id}",
            error_id=error_record.error_id,
            action_type="fallback",
            parameters={
                "fallback_endpoint": "backup_endpoint",
                "timeout": 30
            }
        )
    
    async def _recover_database_retry(self, error_record: ErrorRecord) -> Optional[RecoveryAction]:
        """Retry database operation."""
        return RecoveryAction(
            action_id=f"db_retry_{error_record.error_id}",
            error_id=error_record.error_id,
            action_type="retry",
            parameters={
                "retry_count": error_record.retry_count + 1,
                "backoff_seconds": 2,
                "max_retries": 5
            }
        )
    
    async def _recover_database_fallback(self, error_record: ErrorRecord) -> Optional[RecoveryAction]:
        """Fallback to read-only database or cache."""
        return RecoveryAction(
            action_id=f"db_fallback_{error_record.error_id}",
            error_id=error_record.error_id,
            action_type="fallback",
            parameters={
                "fallback_type": "read_only",
                "cache_ttl": 300
            }
        )
    
    async def _recover_external_api_retry(self, error_record: ErrorRecord) -> Optional[RecoveryAction]:
        """Retry external API call."""
        return RecoveryAction(
            action_id=f"api_retry_{error_record.error_id}",
            error_id=error_record.error_id,
            action_type="retry",
            parameters={
                "retry_count": error_record.retry_count + 1,
                "backoff_seconds": 10,
                "max_retries": 3
            }
        )
    
    async def _recover_external_api_fallback(self, error_record: ErrorRecord) -> Optional[RecoveryAction]:
        """Fallback to cached data or alternative API."""
        return RecoveryAction(
            action_id=f"api_fallback_{error_record.error_id}",
            error_id=error_record.error_id,
            action_type="fallback",
            parameters={
                "fallback_type": "cached_data",
                "cache_ttl": 600
            }
        )
    
    # Recovery Action Executors
    async def _execute_retry_action(self, recovery_action: RecoveryAction) -> Dict[str, Any]:
        """Execute retry action."""
        try:
            # Simulate retry logic
            backoff_seconds = recovery_action.parameters.get("backoff_seconds", 1)
            await asyncio.sleep(backoff_seconds)
            
            # In a real implementation, this would retry the original operation
            return {"status": "success", "message": "Retry completed"}
            
        except Exception as e:
            return {"status": "failed", "error": str(e)}
    
    async def _execute_fallback_action(self, recovery_action: RecoveryAction) -> Dict[str, Any]:
        """Execute fallback action."""
        try:
            # Simulate fallback logic
            fallback_method = recovery_action.parameters.get("fallback_method", "default")
            
            # In a real implementation, this would execute the fallback method
            return {"status": "success", "message": f"Fallback {fallback_method} completed"}
            
        except Exception as e:
            return {"status": "failed", "error": str(e)}
    
    async def _execute_cleanup_action(self, recovery_action: RecoveryAction) -> Dict[str, Any]:
        """Execute cleanup action."""
        try:
            # Simulate cleanup logic
            cleanup_type = recovery_action.parameters.get("cleanup_type", "default")
            
            # In a real implementation, this would clean up resources
            return {"status": "success", "message": f"Cleanup {cleanup_type} completed"}
            
        except Exception as e:
            return {"status": "failed", "error": str(e)}
    
    async def _execute_scale_action(self, recovery_action: RecoveryAction) -> Dict[str, Any]:
        """Execute scale action."""
        try:
            # Simulate scaling logic
            scale_type = recovery_action.parameters.get("scale_type", "horizontal")
            target_instances = recovery_action.parameters.get("target_instances", 2)
            
            # In a real implementation, this would scale resources
            return {
                "status": "success",
                "message": f"Scaling {scale_type} to {target_instances} instances completed"
            }
            
        except Exception as e:
            return {"status": "failed", "error": str(e)}
    
    # Error Handler Implementations
    async def _handle_connection_error(self, error_record: ErrorRecord):
        """Handle connection errors."""
        logger.warning(f"Connection error handled: {error_record.error_message}")
    
    async def _handle_authentication_error(self, error_record: ErrorRecord):
        """Handle authentication errors."""
        logger.warning(f"Authentication error handled: {error_record.error_message}")
    
    async def _handle_authorization_error(self, error_record: ErrorRecord):
        """Handle authorization errors."""
        logger.warning(f"Authorization error handled: {error_record.error_message}")
    
    async def _handle_validation_error(self, error_record: ErrorRecord):
        """Handle validation errors."""
        logger.warning(f"Validation error handled: {error_record.error_message}")
    
    async def _handle_processing_error(self, error_record: ErrorRecord):
        """Handle processing errors."""
        logger.warning(f"Processing error handled: {error_record.error_message}")
    
    async def _handle_resource_error(self, error_record: ErrorRecord):
        """Handle resource errors."""
        logger.warning(f"Resource error handled: {error_record.error_message}")
    
    async def _handle_network_error(self, error_record: ErrorRecord):
        """Handle network errors."""
        logger.warning(f"Network error handled: {error_record.error_message}")
    
    async def _handle_database_error(self, error_record: ErrorRecord):
        """Handle database errors."""
        logger.warning(f"Database error handled: {error_record.error_message}")
    
    async def _handle_external_api_error(self, error_record: ErrorRecord):
        """Handle external API errors."""
        logger.warning(f"External API error handled: {error_record.error_message}")
    
    async def _handle_system_error(self, error_record: ErrorRecord):
        """Handle system errors."""
        logger.warning(f"System error handled: {error_record.error_message}")
    
    async def _cleanup_old_errors(self):
        """Background task to clean up old error records."""
        while True:
            try:
                await asyncio.sleep(3600)  # Run every hour
                
                cutoff_time = datetime.utcnow() - timedelta(days=self.error_retention_days)
                
                # Clean up local error records
                self.error_records = [
                    record for record in self.error_records
                    if record.timestamp > cutoff_time
                ]
                
                # Clean up old recovery actions
                self.recovery_actions = [
                    action for action in self.recovery_actions
                    if action.executed_at and action.executed_at > cutoff_time
                ]
                
                logger.info(f"Cleaned up old error records. Current count: {len(self.error_records)}")
                
            except Exception as e:
                logger.error(f"Error in cleanup task: {e}")
    
    async def get_error_statistics(self, hours: int = 24) -> Dict[str, Any]:
        """Get error statistics for the specified time period."""
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=hours)
            
            # Filter recent errors
            recent_errors = [
                record for record in self.error_records
                if record.timestamp > cutoff_time
            ]
            
            # Calculate statistics
            total_errors = len(recent_errors)
            errors_by_severity = {}
            errors_by_category = {}
            resolved_errors = 0
            
            for error in recent_errors:
                # Count by severity
                severity = error.severity.value
                errors_by_severity[severity] = errors_by_severity.get(severity, 0) + 1
                
                # Count by category
                category = error.error_category.value
                errors_by_category[category] = errors_by_category.get(category, 0) + 1
                
                # Count resolved
                if error.resolved:
                    resolved_errors += 1
            
            return {
                "time_period_hours": hours,
                "total_errors": total_errors,
                "resolved_errors": resolved_errors,
                "resolution_rate": (resolved_errors / total_errors * 100) if total_errors > 0 else 0,
                "errors_by_severity": errors_by_severity,
                "errors_by_category": errors_by_category,
                "active_circuit_breakers": len([
                    cb for cb in self.circuit_breakers.values()
                    if cb["state"] == "open"
                ]),
                "recovery_actions_executed": len([
                    action for action in self.recovery_actions
                    if action.executed and action.executed_at > cutoff_time
                ])
            }
            
        except Exception as e:
            logger.error(f"Error getting error statistics: {e}")
            return {"error": str(e)}
    
    async def get_recent_errors(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get recent error records."""
        try:
            recent_errors = sorted(
                self.error_records,
                key=lambda x: x.timestamp,
                reverse=True
            )[:limit]
            
            return [asdict(error) for error in recent_errors]
            
        except Exception as e:
            logger.error(f"Error getting recent errors: {e}")
            return []


# Global instance
enhanced_error_handling_service = EnhancedErrorHandlingService()
