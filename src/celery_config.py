"""
Celery configuration for async task processing.
"""
import os
from celery import Celery
from kombu import Queue

# Redis configuration
REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
REDIS_RESULT_BACKEND = os.getenv('REDIS_RESULT_BACKEND', 'redis://localhost:6379/0')

# Celery configuration
celery_app = Celery('ai_processor')

# Basic configuration
celery_app.conf.update(
    # Broker settings
    broker_url=REDIS_URL,
    result_backend=REDIS_RESULT_BACKEND,
    
    # Task settings
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    
    # Worker settings
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    worker_disable_rate_limits=False,
    
    # Task routing
    task_routes={
        'process_ai_request': {'queue': 'ai_processing'},
        'process_chat_message': {'queue': 'chat_processing'},
        'process_file_upload': {'queue': 'file_processing'},
    },
    
    # Queue configuration
    task_default_queue='default',
    task_queues=(
        Queue('default', routing_key='default'),
        Queue('ai_processing', routing_key='ai_processing'),
        Queue('chat_processing', routing_key='chat_processing'),
        Queue('file_processing', routing_key='file_processing'),
    ),
    
    # Task time limits
    task_time_limit=180,  # 3 minutes hard limit (reduced from 5 minutes)
    task_soft_time_limit=120,  # 2 minutes soft limit (reduced from 4 minutes)
    
    # Result settings
    result_expires=3600,  # 1 hour
    result_persistent=True,
    
    # Monitoring
    worker_send_task_events=True,
    task_send_sent_event=True,
    
    # Error handling
    task_reject_on_worker_lost=True,
    task_ignore_result=False,
    
    # Concurrency
    worker_concurrency=4,
    worker_max_tasks_per_child=1000,
    
    # Beat schedule for periodic tasks
    beat_schedule={
        'cleanup-expired-sessions': {
            'task': 'cleanup_expired_sessions',
            'schedule': 300.0,  # Every 5 minutes
        },
        'health-check': {
            'task': 'health_check',
            'schedule': 60.0,  # Every minute
        },
    },
)

# Task priority levels
TASK_PRIORITY_HIGH = 1
TASK_PRIORITY_NORMAL = 5
TASK_PRIORITY_LOW = 9

# Task retry configuration
TASK_RETRY_CONFIG = {
    'max_retries': 3,
    'countdown': 60,  # 1 minute
    'retry_backoff': True,
    'retry_backoff_max': 600,  # 10 minutes
    'retry_jitter': True,
}

# Rate limiting configuration
RATE_LIMIT_CONFIG = {
    'user_requests_per_minute': 10,
    'user_requests_per_hour': 100,
    'session_requests_per_minute': 5,
    'global_requests_per_minute': 1000,
}

# Monitoring configuration
MONITORING_CONFIG = {
    'enable_metrics': True,
    'metrics_retention_days': 7,
    'alert_thresholds': {
        'queue_size': 100,
        'error_rate': 0.05,  # 5%
        'avg_processing_time': 120,  # 2 minutes
    }
}
