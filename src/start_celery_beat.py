#!/usr/bin/env python3
"""
Startup script for Celery beat scheduler.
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
    """Start Celery beat scheduler."""
    try:
        logger.info("Starting Celery beat scheduler...")
        
        # Import the worker service to register tasks
        from services.ai_worker_service import ai_worker_service, celery_app
        
        # Start beat scheduler
        beat = celery_app.Beat(
            loglevel='info',
            schedule_filename='celerybeat-schedule'
        )
        
        logger.info("Celery beat scheduler started successfully")
        beat.start()
        
    except Exception as e:
        logger.error(f"Failed to start Celery beat scheduler: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()
