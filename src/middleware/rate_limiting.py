"""
Rate limiting middleware for API endpoints.
"""
import sys
import os
import time
import logging
from typing import Dict, List, Optional, Callable
from datetime import datetime, timedelta
from fastapi import Request, HTTPException, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

logger = logging.getLogger(__name__)


class RateLimiter:
    """Rate limiter for tracking and enforcing request limits."""
    
    def __init__(self):
        # Request tracking: identifier -> [timestamps]
        self.user_requests: Dict[str, List[datetime]] = {}
        self.ip_requests: Dict[str, List[datetime]] = {}
        self.session_requests: Dict[str, List[datetime]] = {}
        
        # Rate limit configurations
        self.limits = {
            'user_per_minute': 10,
            'user_per_hour': 100,
            'ip_per_minute': 50,
            'ip_per_hour': 500,
            'session_per_minute': 5,
            'session_per_hour': 50
        }
        
        # Cleanup tracking
        self.last_cleanup = datetime.utcnow()
        self.cleanup_interval = timedelta(minutes=5)
    
    async def check_rate_limit(
        self,
        user_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Check if request is within rate limits.
        
        Args:
            user_id: User identifier
            ip_address: IP address
            session_id: Session identifier
            
        Returns:
            Rate limit check result
        """
        try:
            now = datetime.utcnow()
            
            # Check user rate limit
            if user_id:
                user_result = self._check_user_rate_limit(user_id, now)
                if not user_result['allowed']:
                    return user_result
            
            # Check IP rate limit
            if ip_address:
                ip_result = self._check_ip_rate_limit(ip_address, now)
                if not ip_result['allowed']:
                    return ip_result
            
            # Check session rate limit
            if session_id:
                session_result = self._check_session_rate_limit(session_id, now)
                if not session_result['allowed']:
                    return session_result
            
            # All checks passed
            return {
                'allowed': True,
                'message': 'Rate limit check passed'
            }
            
        except Exception as e:
            logger.error(f"Error checking rate limit: {e}")
            return {
                'allowed': False,
                'error': str(e),
                'message': 'Rate limit check failed'
            }
    
    def _check_user_rate_limit(self, user_id: str, now: datetime) -> Dict[str, Any]:
        """Check user-specific rate limits."""
        try:
            # Initialize user tracking if needed
            if user_id not in self.user_requests:
                self.user_requests[user_id] = []
            
            # Clean old requests
            minute_ago = now - timedelta(minutes=1)
            hour_ago = now - timedelta(hours=1)
            
            self.user_requests[user_id] = [
                ts for ts in self.user_requests[user_id] if ts > hour_ago
            ]
            
            # Count requests in time windows
            minute_requests = [ts for ts in self.user_requests[user_id] if ts > minute_ago]
            hour_requests = self.user_requests[user_id]
            
            # Check limits
            if len(minute_requests) >= self.limits['user_per_minute']:
                return {
                    'allowed': False,
                    'limit_type': 'user_per_minute',
                    'limit': self.limits['user_per_minute'],
                    'current': len(minute_requests),
                    'reset_time': (minute_requests[0] + timedelta(minutes=1)).isoformat(),
                    'message': f'User rate limit exceeded: {len(minute_requests)}/{self.limits["user_per_minute"]} requests per minute'
                }
            
            if len(hour_requests) >= self.limits['user_per_hour']:
                return {
                    'allowed': False,
                    'limit_type': 'user_per_hour',
                    'limit': self.limits['user_per_hour'],
                    'current': len(hour_requests),
                    'reset_time': (hour_requests[0] + timedelta(hours=1)).isoformat(),
                    'message': f'User rate limit exceeded: {len(hour_requests)}/{self.limits["user_per_hour"]} requests per hour'
                }
            
            # Record this request
            self.user_requests[user_id].append(now)
            
            return {
                'allowed': True,
                'minute_remaining': self.limits['user_per_minute'] - len(minute_requests) - 1,
                'hour_remaining': self.limits['user_per_hour'] - len(hour_requests) - 1
            }
            
        except Exception as e:
            logger.error(f"Error checking user rate limit for {user_id}: {e}")
            return {
                'allowed': False,
                'error': str(e),
                'message': 'User rate limit check failed'
            }
    
    def _check_ip_rate_limit(self, ip_address: str, now: datetime) -> Dict[str, Any]:
        """Check IP-specific rate limits."""
        try:
            # Initialize IP tracking if needed
            if ip_address not in self.ip_requests:
                self.ip_requests[ip_address] = []
            
            # Clean old requests
            minute_ago = now - timedelta(minutes=1)
            hour_ago = now - timedelta(hours=1)
            
            self.ip_requests[ip_address] = [
                ts for ts in self.ip_requests[ip_address] if ts > hour_ago
            ]
            
            # Count requests in time windows
            minute_requests = [ts for ts in self.ip_requests[ip_address] if ts > minute_ago]
            hour_requests = self.ip_requests[ip_address]
            
            # Check limits
            if len(minute_requests) >= self.limits['ip_per_minute']:
                return {
                    'allowed': False,
                    'limit_type': 'ip_per_minute',
                    'limit': self.limits['ip_per_minute'],
                    'current': len(minute_requests),
                    'reset_time': (minute_requests[0] + timedelta(minutes=1)).isoformat(),
                    'message': f'IP rate limit exceeded: {len(minute_requests)}/{self.limits["ip_per_minute"]} requests per minute'
                }
            
            if len(hour_requests) >= self.limits['ip_per_hour']:
                return {
                    'allowed': False,
                    'limit_type': 'ip_per_hour',
                    'limit': self.limits['ip_per_hour'],
                    'current': len(hour_requests),
                    'reset_time': (hour_requests[0] + timedelta(hours=1)).isoformat(),
                    'message': f'IP rate limit exceeded: {len(hour_requests)}/{self.limits["ip_per_hour"]} requests per hour'
                }
            
            # Record this request
            self.ip_requests[ip_address].append(now)
            
            return {
                'allowed': True,
                'minute_remaining': self.limits['ip_per_minute'] - len(minute_requests) - 1,
                'hour_remaining': self.limits['ip_per_hour'] - len(hour_requests) - 1
            }
            
        except Exception as e:
            logger.error(f"Error checking IP rate limit for {ip_address}: {e}")
            return {
                'allowed': False,
                'error': str(e),
                'message': 'IP rate limit check failed'
            }
    
    def _check_session_rate_limit(self, session_id: str, now: datetime) -> Dict[str, Any]:
        """Check session-specific rate limits."""
        try:
            # Initialize session tracking if needed
            if session_id not in self.session_requests:
                self.session_requests[session_id] = []
            
            # Clean old requests
            minute_ago = now - timedelta(minutes=1)
            hour_ago = now - timedelta(hours=1)
            
            self.session_requests[session_id] = [
                ts for ts in self.session_requests[session_id] if ts > hour_ago
            ]
            
            # Count requests in time windows
            minute_requests = [ts for ts in self.session_requests[session_id] if ts > minute_ago]
            hour_requests = self.session_requests[session_id]
            
            # Check limits
            if len(minute_requests) >= self.limits['session_per_minute']:
                return {
                    'allowed': False,
                    'limit_type': 'session_per_minute',
                    'limit': self.limits['session_per_minute'],
                    'current': len(minute_requests),
                    'reset_time': (minute_requests[0] + timedelta(minutes=1)).isoformat(),
                    'message': f'Session rate limit exceeded: {len(minute_requests)}/{self.limits["session_per_minute"]} requests per minute'
                }
            
            if len(hour_requests) >= self.limits['session_per_hour']:
                return {
                    'allowed': False,
                    'limit_type': 'session_per_hour',
                    'limit': self.limits['session_per_hour'],
                    'current': len(hour_requests),
                    'reset_time': (hour_requests[0] + timedelta(hours=1)).isoformat(),
                    'message': f'Session rate limit exceeded: {len(hour_requests)}/{self.limits["session_per_hour"]} requests per hour'
                }
            
            # Record this request
            self.session_requests[session_id].append(now)
            
            return {
                'allowed': True,
                'minute_remaining': self.limits['session_per_minute'] - len(minute_requests) - 1,
                'hour_remaining': self.limits['session_per_hour'] - len(hour_requests) - 1
            }
            
        except Exception as e:
            logger.error(f"Error checking session rate limit for {session_id}: {e}")
            return {
                'allowed': False,
                'error': str(e),
                'message': 'Session rate limit check failed'
            }
    
    def get_rate_limit_stats(self) -> Dict[str, Any]:
        """Get current rate limiting statistics."""
        try:
            now = datetime.utcnow()
            minute_ago = now - timedelta(minutes=1)
            hour_ago = now - timedelta(hours=1)
            
            # Calculate active users, IPs, and sessions
            active_users = len([
                user_id for user_id, requests in self.user_requests.items()
                if any(ts > minute_ago for ts in requests)
            ])
            
            active_ips = len([
                ip for ip, requests in self.ip_requests.items()
                if any(ts > minute_ago for ts in requests)
            ])
            
            active_sessions = len([
                session_id for session_id, requests in self.session_requests.items()
                if any(ts > minute_ago for ts in requests)
            ])
            
            return {
                'active_users': active_users,
                'active_ips': active_ips,
                'active_sessions': active_sessions,
                'total_users': len(self.user_requests),
                'total_ips': len(self.ip_requests),
                'total_sessions': len(self.session_requests),
                'limits': self.limits.copy(),
                'timestamp': now.isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting rate limit stats: {e}")
            return {'error': str(e)}
    
    def cleanup_old_requests(self):
        """Clean up old request tracking data."""
        try:
            now = datetime.utcnow()
            hour_ago = now - timedelta(hours=1)
            
            # Clean user requests
            for user_id in list(self.user_requests.keys()):
                self.user_requests[user_id] = [
                    ts for ts in self.user_requests[user_id] if ts > hour_ago
                ]
                if not self.user_requests[user_id]:
                    del self.user_requests[user_id]
            
            # Clean IP requests
            for ip in list(self.ip_requests.keys()):
                self.ip_requests[ip] = [
                    ts for ts in self.ip_requests[ip] if ts > hour_ago
                ]
                if not self.ip_requests[ip]:
                    del self.ip_requests[ip]
            
            # Clean session requests
            for session_id in list(self.session_requests.keys()):
                self.session_requests[session_id] = [
                    ts for ts in self.session_requests[session_id] if ts > hour_ago
                ]
                if not self.session_requests[session_id]:
                    del self.session_requests[session_id]
            
            self.last_cleanup = now
            
        except Exception as e:
            logger.error(f"Error cleaning up old requests: {e}")


class RateLimitingMiddleware(BaseHTTPMiddleware):
    """FastAPI middleware for rate limiting."""
    
    def __init__(self, app, rate_limiter: RateLimiter = None):
        super().__init__(app)
        self.rate_limiter = rate_limiter or RateLimiter()
        
        # Endpoints to exclude from rate limiting
        self.excluded_paths = {
            '/health',
            '/metrics',
            '/docs',
            '/openapi.json',
            '/favicon.ico'
        }
        
        # Endpoints with different rate limits
        self.special_limits = {
            '/api/auth/login': {'user_per_minute': 5, 'ip_per_minute': 20},
            '/api/auth/register': {'user_per_minute': 3, 'ip_per_minute': 10},
            '/api/upload': {'user_per_minute': 5, 'ip_per_minute': 20}
        }
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Process request with rate limiting."""
        try:
            # Skip rate limiting for excluded paths
            if request.url.path in self.excluded_paths:
                return await call_next(request)
            
            # Get request identifiers
            user_id = self._get_user_id(request)
            ip_address = self._get_client_ip(request)
            session_id = self._get_session_id(request)
            
            # Check for special rate limits
            special_limit = self.special_limits.get(request.url.path)
            if special_limit:
                # Temporarily apply special limits
                original_limits = self.rate_limiter.limits.copy()
                self.rate_limiter.limits.update(special_limit)
            
            try:
                # Check rate limit
                rate_limit_result = await self.rate_limiter.check_rate_limit(
                    user_id=user_id,
                    ip_address=ip_address,
                    session_id=session_id
                )
                
                if not rate_limit_result['allowed']:
                    return JSONResponse(
                        status_code=429,
                        content={
                            'error': 'Rate limit exceeded',
                            'message': rate_limit_result['message'],
                            'limit_type': rate_limit_result.get('limit_type'),
                            'limit': rate_limit_result.get('limit'),
                            'current': rate_limit_result.get('current'),
                            'reset_time': rate_limit_result.get('reset_time')
                        },
                        headers={
                            'Retry-After': '60',
                            'X-RateLimit-Limit': str(rate_limit_result.get('limit', '')),
                            'X-RateLimit-Remaining': '0',
                            'X-RateLimit-Reset': rate_limit_result.get('reset_time', '')
                        }
                    )
                
                # Add rate limit headers to response
                response = await call_next(request)
                
                # Add rate limit headers
                if 'minute_remaining' in rate_limit_result:
                    response.headers['X-RateLimit-Remaining'] = str(rate_limit_result['minute_remaining'])
                if 'hour_remaining' in rate_limit_result:
                    response.headers['X-RateLimit-Remaining-Hour'] = str(rate_limit_result['hour_remaining'])
                
                return response
                
            finally:
                # Restore original limits if special limits were applied
                if special_limit:
                    self.rate_limiter.limits = original_limits
            
        except Exception as e:
            logger.error(f"Error in rate limiting middleware: {e}")
            # Continue without rate limiting if there's an error
            return await call_next(request)
    
    def _get_user_id(self, request: Request) -> Optional[str]:
        """Extract user ID from request."""
        try:
            # Try to get from headers
            user_id = request.headers.get('X-User-ID')
            if user_id:
                return user_id
            
            # Try to get from query parameters
            user_id = request.query_params.get('user_id')
            if user_id:
                return user_id
            
            # Try to get from JWT token (if available)
            # This would require JWT decoding logic
            
            return None
            
        except Exception as e:
            logger.error(f"Error extracting user ID: {e}")
            return None
    
    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP address from request."""
        try:
            # Check for forwarded IP
            forwarded_for = request.headers.get('X-Forwarded-For')
            if forwarded_for:
                return forwarded_for.split(',')[0].strip()
            
            # Check for real IP
            real_ip = request.headers.get('X-Real-IP')
            if real_ip:
                return real_ip
            
            # Fall back to client host
            return request.client.host if request.client else 'unknown'
            
        except Exception as e:
            logger.error(f"Error extracting client IP: {e}")
            return 'unknown'
    
    def _get_session_id(self, request: Request) -> Optional[str]:
        """Extract session ID from request."""
        try:
            # Try to get from headers
            session_id = request.headers.get('X-Session-ID')
            if session_id:
                return session_id
            
            # Try to get from query parameters
            session_id = request.query_params.get('session_id')
            if session_id:
                return session_id
            
            # Try to get from cookies
            session_id = request.cookies.get('session_id')
            if session_id:
                return session_id
            
            return None
            
        except Exception as e:
            logger.error(f"Error extracting session ID: {e}")
            return None


# Global rate limiter instance
rate_limiter = RateLimiter()
