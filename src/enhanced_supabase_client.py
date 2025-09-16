"""
Enhanced Supabase client with circuit breaker and reliability features.
"""
import os
import asyncio
import time
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from enum import Enum
from dotenv import load_dotenv
from supabase import create_client, Client
import logging

load_dotenv()

class CircuitState(Enum):
    CLOSED = "closed"      # Normal operation
    OPEN = "open"          # Circuit is open, failing fast
    HALF_OPEN = "half_open"  # Testing if service is back

@dataclass
class CircuitBreakerConfig:
    failure_threshold: int = 5
    recovery_timeout: int = 60  # seconds
    success_threshold: int = 3

class CircuitBreaker:
    """Circuit breaker pattern implementation for Supabase operations"""
    
    def __init__(self, config: CircuitBreakerConfig):
        self.config = config
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time = 0
        self.logger = logging.getLogger(__name__)
    
    def can_execute(self) -> bool:
        """Check if operation can be executed based on circuit state"""
        if self.state == CircuitState.CLOSED:
            return True
        elif self.state == CircuitState.OPEN:
            if time.time() - self.last_failure_time > self.config.recovery_timeout:
                self.state = CircuitState.HALF_OPEN
                self.success_count = 0
                return True
            return False
        elif self.state == CircuitState.HALF_OPEN:
            return True
        return False
    
    def on_success(self):
        """Handle successful operation"""
        if self.state == CircuitState.HALF_OPEN:
            self.success_count += 1
            if self.success_count >= self.config.success_threshold:
                self.state = CircuitState.CLOSED
                self.failure_count = 0
                self.logger.info("Circuit breaker: Service recovered, circuit closed")
        else:
            self.failure_count = 0
    
    def on_failure(self):
        """Handle failed operation"""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.state == CircuitState.HALF_OPEN:
            self.state = CircuitState.OPEN
            self.logger.warning("Circuit breaker: Service still failing, circuit opened")
        elif self.failure_count >= self.config.failure_threshold:
            self.state = CircuitState.OPEN
            self.logger.warning(f"Circuit breaker: Too many failures ({self.failure_count}), circuit opened")

class EnhancedSupabaseClient:
    """Enhanced Supabase client with reliability features"""
    
    def __init__(self, user_jwt_token: Optional[str] = None):
        self.user_jwt_token = user_jwt_token
        self.circuit_breaker = CircuitBreaker(CircuitBreakerConfig())
        self.logger = logging.getLogger(__name__)
        
        # Initialize Supabase client
        self._init_supabase_client()
    
    def _init_supabase_client(self):
        """Initialize Supabase client with proper configuration"""
        supabase_url = os.getenv("SUPABASE_URL")
        
        if self.user_jwt_token:
            # User-authenticated client for RLS operations
            supabase_anon_key = os.getenv("SUPABASE_ANON_KEY")
            if not supabase_url or not supabase_anon_key:
                raise RuntimeError("Missing Supabase environment variables for user client")
            self.supabase = create_client(supabase_url, supabase_anon_key)
            # Set the user's JWT token in the Authorization header for RLS
            self.supabase.postgrest.auth(self.user_jwt_token)
        else:
            # Service role client for admin operations
            supabase_service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
            if not supabase_url or not supabase_service_key:
                raise RuntimeError("Missing Supabase environment variables for service client")
            self.supabase = create_client(supabase_url, supabase_service_key)
    
    async def execute_with_circuit_breaker(self, operation_name: str, operation_func, *args, **kwargs):
        """Execute operation with circuit breaker protection"""
        if not self.circuit_breaker.can_execute():
            self.logger.warning(f"Circuit breaker: {operation_name} blocked, circuit is open")
            raise Exception(f"Service temporarily unavailable (circuit breaker open)")
        
        try:
            result = await operation_func(*args, **kwargs)
            self.circuit_breaker.on_success()
            return result
        except Exception as e:
            self.circuit_breaker.on_failure()
            self.logger.error(f"Circuit breaker: {operation_name} failed: {e}")
            raise e
    
    async def insert_with_retry(self, table: str, data: Dict[str, Any], max_retries: int = 3) -> Dict[str, Any]:
        """Insert data with retry logic and circuit breaker"""
        async def _insert():
            for attempt in range(max_retries):
                try:
                    result = self.supabase.table(table).insert(data).execute()
                    if result.data:
                        return result.data[0]
                    else:
                        raise Exception("No data returned from insert")
                except Exception as e:
                    if attempt < max_retries - 1:
                        await asyncio.sleep(2 ** attempt)  # Exponential backoff
                        continue
                    raise e
        
        return await self.execute_with_circuit_breaker(f"insert_{table}", _insert)
    
    async def select_with_retry(self, table: str, filters: Dict[str, Any] = None, max_retries: int = 3) -> List[Dict[str, Any]]:
        """Select data with retry logic and circuit breaker"""
        async def _select():
            for attempt in range(max_retries):
                try:
                    query = self.supabase.table(table).select("*")
                    
                    # Apply filters
                    if filters:
                        for key, value in filters.items():
                            query = query.eq(key, value)
                    
                    result = query.execute()
                    return result.data or []
                except Exception as e:
                    if attempt < max_retries - 1:
                        await asyncio.sleep(2 ** attempt)  # Exponential backoff
                        continue
                    raise e
        
        return await self.execute_with_circuit_breaker(f"select_{table}", _select)
    
    async def update_with_retry(self, table: str, data: Dict[str, Any], filters: Dict[str, Any], max_retries: int = 3) -> Dict[str, Any]:
        """Update data with retry logic and circuit breaker"""
        async def _update():
            for attempt in range(max_retries):
                try:
                    query = self.supabase.table(table).update(data)
                    
                    # Apply filters
                    for key, value in filters.items():
                        query = query.eq(key, value)
                    
                    result = query.execute()
                    if result.data:
                        return result.data[0]
                    else:
                        raise Exception("No data returned from update")
                except Exception as e:
                    if attempt < max_retries - 1:
                        await asyncio.sleep(2 ** attempt)  # Exponential backoff
                        continue
                    raise e
        
        return await self.execute_with_circuit_breaker(f"update_{table}", _update)
    
    async def delete_with_retry(self, table: str, filters: Dict[str, Any], max_retries: int = 3) -> bool:
        """Delete data with retry logic and circuit breaker"""
        async def _delete():
            for attempt in range(max_retries):
                try:
                    query = self.supabase.table(table).delete()
                    
                    # Apply filters
                    for key, value in filters.items():
                        query = query.eq(key, value)
                    
                    result = query.execute()
                    return True
                except Exception as e:
                    if attempt < max_retries - 1:
                        await asyncio.sleep(2 ** attempt)  # Exponential backoff
                        continue
                    raise e
        
        return await self.execute_with_circuit_breaker(f"delete_{table}", _delete)
    
    async def close(self):
        """Close the client (no-op for now)"""
        pass

# Global instance for service role operations
enhanced_supabase_client = EnhancedSupabaseClient()
