#!/usr/bin/env python3
"""
Startup script for Celery worker.
"""
import os
import sys
import logging
from celery import Celery

# Add project root to path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

def main():
    """Start Celery worker."""
    try:
        logger.info("Starting Celery worker...")
        
        # Import the worker service to register tasks
        from services.ai_worker_service import ai_worker_service, celery_app
        
        # Start worker
        worker = celery_app.Worker(
            loglevel='info',
            concurrency=4,
            queues=['ai_processing', 'chat_processing', 'file_processing', 'default']
        )
        
        logger.info("Celery worker started successfully")
        worker.start()
        
    except Exception as e:
        logger.error(f"Failed to start Celery worker: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()
