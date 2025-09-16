"""
Production deployment configuration for the concurrent AI system.
"""
import os
import logging
from typing import Dict, Any, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class ProductionConfig:
    """Production configuration settings."""
    
    # Server Configuration
    host: str = "0.0.0.0"
    port: int = 8000
    workers: int = 4
    worker_class: str = "uvicorn.workers.UvicornWorker"
    worker_connections: int = 1000
    max_requests: int = 1000
    max_requests_jitter: int = 100
    timeout: int = 30
    keepalive: int = 2
    
    # Database Configuration
    database_url: str = os.getenv("DATABASE_URL", "postgresql://user:password@localhost:5432/adp_code")
    database_pool_size: int = 20
    database_max_overflow: int = 30
    database_pool_timeout: int = 30
    database_pool_recycle: int = 3600
    
    # Redis Configuration
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    redis_max_connections: int = 100
    redis_retry_on_timeout: bool = True
    redis_socket_keepalive: bool = True
    redis_socket_keepalive_options: Dict[int, int] = None
    
    # Celery Configuration
    celery_broker_url: str = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")
    celery_result_backend: str = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")
    celery_worker_concurrency: int = 4
    celery_worker_prefetch_multiplier: int = 1
    celery_task_acks_late: bool = True
    celery_task_time_limit: int = 300
    celery_task_soft_time_limit: int = 240
    celery_worker_max_tasks_per_child: int = 1000
    
    # Security Configuration
    secret_key: str = os.getenv("SECRET_KEY", "your-secret-key-here")
    jwt_secret_key: str = os.getenv("JWT_SECRET_KEY", "your-jwt-secret-key-here")
    jwt_algorithm: str = "HS256"
    jwt_expiration_hours: int = 24
    cors_origins: list = None
    cors_allow_credentials: bool = True
    cors_allow_methods: list = None
    cors_allow_headers: list = None
    
    # Rate Limiting Configuration
    rate_limit_per_minute: int = 60
    rate_limit_per_hour: int = 1000
    rate_limit_per_day: int = 10000
    rate_limit_burst: int = 10
    
    # Monitoring Configuration
    enable_metrics: bool = True
    metrics_port: int = 9090
    enable_health_checks: bool = True
    health_check_interval: int = 30
    enable_error_tracking: bool = True
    error_tracking_dsn: Optional[str] = None
    
    # Logging Configuration
    log_level: str = "INFO"
    log_format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    log_file: Optional[str] = "/var/log/adp-code/app.log"
    log_max_size: int = 100 * 1024 * 1024  # 100MB
    log_backup_count: int = 5
    enable_structured_logging: bool = True
    
    # Performance Configuration
    enable_compression: bool = True
    compression_level: int = 6
    enable_caching: bool = True
    cache_ttl: int = 300
    max_request_size: int = 16 * 1024 * 1024  # 16MB
    max_response_size: int = 16 * 1024 * 1024  # 16MB
    
    # WebSocket Configuration
    websocket_ping_interval: int = 30
    websocket_ping_timeout: int = 10
    websocket_max_connections: int = 1000
    websocket_message_size_limit: int = 1024 * 1024  # 1MB
    
    # AI Service Configuration
    ai_model_timeout: int = 120
    ai_model_max_retries: int = 3
    ai_model_retry_delay: int = 5
    enable_ai_caching: bool = True
    ai_cache_ttl: int = 3600
    
    # Container Configuration
    container_max_instances: int = 100
    container_startup_timeout: int = 60
    container_health_check_timeout: int = 30
    container_cleanup_interval: int = 300
    container_max_age: int = 3600
    
    # Session Configuration
    session_timeout: int = 3600
    session_cleanup_interval: int = 300
    max_sessions_per_user: int = 10
    session_persistence: bool = True
    
    def __post_init__(self):
        """Initialize default values for lists and complex types."""
        if self.cors_origins is None:
            self.cors_origins = ["*"]
        
        if self.cors_allow_methods is None:
            self.cors_allow_methods = ["GET", "POST", "PUT", "DELETE", "OPTIONS"]
        
        if self.cors_allow_headers is None:
            self.cors_allow_headers = ["*"]
        
        if self.redis_socket_keepalive_options is None:
            self.redis_socket_keepalive_options = {
                1: 1,  # TCP_KEEPIDLE
                2: 3,  # TCP_KEEPINTVL
                3: 5   # TCP_KEEPCNT
            }


class ProductionConfigManager:
    """Manager for production configuration."""
    
    def __init__(self):
        self.config = ProductionConfig()
        self._validate_config()
        self._setup_logging()
    
    def _validate_config(self):
        """Validate production configuration."""
        required_env_vars = [
            "SECRET_KEY",
            "JWT_SECRET_KEY",
            "DATABASE_URL",
            "REDIS_URL"
        ]
        
        missing_vars = []
        for var in required_env_vars:
            if not os.getenv(var):
                missing_vars.append(var)
        
        if missing_vars:
            logger.warning(f"Missing required environment variables: {missing_vars}")
        
        # Validate numeric values
        if self.config.workers < 1:
            raise ValueError("Number of workers must be at least 1")
        
        if self.config.port < 1 or self.config.port > 65535:
            raise ValueError("Port must be between 1 and 65535")
        
        if self.config.rate_limit_per_minute < 1:
            raise ValueError("Rate limit per minute must be at least 1")
        
        logger.info("Production configuration validated successfully")
    
    def _setup_logging(self):
        """Setup production logging configuration."""
        import logging.config
        
        logging_config = {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "standard": {
                    "format": self.config.log_format
                },
                "structured": {
                    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s - %(extra)s"
                }
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "level": self.config.log_level,
                    "formatter": "standard",
                    "stream": "ext://sys.stdout"
                }
            },
            "loggers": {
                "": {
                    "handlers": ["console"],
                    "level": self.config.log_level,
                    "propagate": False
                }
            }
        }
        
        # Add file handler if log file is specified
        if self.config.log_file:
            logging_config["handlers"]["file"] = {
                "class": "logging.handlers.RotatingFileHandler",
                "level": self.config.log_level,
                "formatter": "structured" if self.config.enable_structured_logging else "standard",
                "filename": self.config.log_file,
                "maxBytes": self.config.log_max_size,
                "backupCount": self.config.log_backup_count
            }
            logging_config["loggers"][""]["handlers"].append("file")
        
        logging.config.dictConfig(logging_config)
        logger.info("Production logging configured")
    
    def get_gunicorn_config(self) -> Dict[str, Any]:
        """Get Gunicorn configuration for production deployment."""
        return {
            "bind": f"{self.config.host}:{self.config.port}",
            "workers": self.config.workers,
            "worker_class": self.config.worker_class,
            "worker_connections": self.config.worker_connections,
            "max_requests": self.config.max_requests,
            "max_requests_jitter": self.config.max_requests_jitter,
            "timeout": self.config.timeout,
            "keepalive": self.config.keepalive,
            "preload_app": True,
            "accesslog": "-",
            "errorlog": "-",
            "loglevel": self.config.log_level.lower(),
            "access_log_format": '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s" %(D)s',
            "worker_tmp_dir": "/dev/shm",
            "forwarded_allow_ips": "*",
            "secure_scheme_headers": {
                "X-FORWARDED-PROTOCOL": "ssl",
                "X-FORWARDED-PROTO": "https",
                "X-FORWARDED-SSL": "on"
            }
        }
    
    def get_celery_config(self) -> Dict[str, Any]:
        """Get Celery configuration for production deployment."""
        return {
            "broker_url": self.config.celery_broker_url,
            "result_backend": self.config.celery_result_backend,
            "worker_concurrency": self.config.celery_worker_concurrency,
            "worker_prefetch_multiplier": self.config.celery_worker_prefetch_multiplier,
            "task_acks_late": self.config.celery_task_acks_late,
            "task_time_limit": self.config.celery_task_time_limit,
            "task_soft_time_limit": self.config.celery_task_soft_time_limit,
            "worker_max_tasks_per_child": self.config.celery_worker_max_tasks_per_child,
            "task_serializer": "json",
            "accept_content": ["json"],
            "result_serializer": "json",
            "timezone": "UTC",
            "enable_utc": True,
            "task_track_started": True,
            "task_reject_on_worker_lost": True,
            "worker_disable_rate_limits": False,
            "worker_log_format": "[%(asctime)s: %(levelname)s/%(processName)s] %(message)s",
            "worker_log_color": False
        }
    
    def get_redis_config(self) -> Dict[str, Any]:
        """Get Redis configuration for production deployment."""
        return {
            "url": self.config.redis_url,
            "max_connections": self.config.redis_max_connections,
            "retry_on_timeout": self.config.redis_retry_on_timeout,
            "socket_keepalive": self.config.redis_socket_keepalive,
            "socket_keepalive_options": self.config.redis_socket_keepalive_options,
            "decode_responses": True,
            "health_check_interval": 30
        }
    
    def get_security_config(self) -> Dict[str, Any]:
        """Get security configuration for production deployment."""
        return {
            "secret_key": self.config.secret_key,
            "jwt_secret_key": self.config.jwt_secret_key,
            "jwt_algorithm": self.config.jwt_algorithm,
            "jwt_expiration_hours": self.config.jwt_expiration_hours,
            "cors_origins": self.config.cors_origins,
            "cors_allow_credentials": self.config.cors_allow_credentials,
            "cors_allow_methods": self.config.cors_allow_methods,
            "cors_allow_headers": self.config.cors_allow_headers
        }
    
    def get_monitoring_config(self) -> Dict[str, Any]:
        """Get monitoring configuration for production deployment."""
        return {
            "enable_metrics": self.config.enable_metrics,
            "metrics_port": self.config.metrics_port,
            "enable_health_checks": self.config.enable_health_checks,
            "health_check_interval": self.config.health_check_interval,
            "enable_error_tracking": self.config.enable_error_tracking,
            "error_tracking_dsn": self.config.error_tracking_dsn
        }
    
    def get_performance_config(self) -> Dict[str, Any]:
        """Get performance configuration for production deployment."""
        return {
            "enable_compression": self.config.enable_compression,
            "compression_level": self.config.compression_level,
            "enable_caching": self.config.enable_caching,
            "cache_ttl": self.config.cache_ttl,
            "max_request_size": self.config.max_request_size,
            "max_response_size": self.config.max_response_size
        }
    
    def get_websocket_config(self) -> Dict[str, Any]:
        """Get WebSocket configuration for production deployment."""
        return {
            "ping_interval": self.config.websocket_ping_interval,
            "ping_timeout": self.config.websocket_ping_timeout,
            "max_connections": self.config.websocket_max_connections,
            "message_size_limit": self.config.websocket_message_size_limit
        }
    
    def get_ai_service_config(self) -> Dict[str, Any]:
        """Get AI service configuration for production deployment."""
        return {
            "model_timeout": self.config.ai_model_timeout,
            "model_max_retries": self.config.ai_model_max_retries,
            "model_retry_delay": self.config.ai_model_retry_delay,
            "enable_caching": self.config.enable_ai_caching,
            "cache_ttl": self.config.ai_cache_ttl
        }
    
    def get_container_config(self) -> Dict[str, Any]:
        """Get container configuration for production deployment."""
        return {
            "max_instances": self.config.container_max_instances,
            "startup_timeout": self.config.container_startup_timeout,
            "health_check_timeout": self.config.container_health_check_timeout,
            "cleanup_interval": self.config.container_cleanup_interval,
            "max_age": self.config.container_max_age
        }
    
    def get_session_config(self) -> Dict[str, Any]:
        """Get session configuration for production deployment."""
        return {
            "timeout": self.config.session_timeout,
            "cleanup_interval": self.config.session_cleanup_interval,
            "max_sessions_per_user": self.config.max_sessions_per_user,
            "persistence": self.config.session_persistence
        }
    
    def get_rate_limiting_config(self) -> Dict[str, Any]:
        """Get rate limiting configuration for production deployment."""
        return {
            "per_minute": self.config.rate_limit_per_minute,
            "per_hour": self.config.rate_limit_per_hour,
            "per_day": self.config.rate_limit_per_day,
            "burst": self.config.rate_limit_burst
        }
    
    def export_config(self) -> Dict[str, Any]:
        """Export complete configuration as dictionary."""
        return {
            "server": self.get_gunicorn_config(),
            "celery": self.get_celery_config(),
            "redis": self.get_redis_config(),
            "security": self.get_security_config(),
            "monitoring": self.get_monitoring_config(),
            "performance": self.get_performance_config(),
            "websocket": self.get_websocket_config(),
            "ai_service": self.get_ai_service_config(),
            "container": self.get_container_config(),
            "session": self.get_session_config(),
            "rate_limiting": self.get_rate_limiting_config()
        }


# Global instance
production_config_manager = ProductionConfigManager()
