"""
Sandbox environment management service.
"""
import sys
import os
import logging
from typing import Dict, List, Any, Optional

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from docker_tools import sandbox_manager
from interfaces.sandbox_interfaces import SandboxManagementInterface
from utils.common_utils import LoggingUtilities, ValidationUtilities

logger = logging.getLogger(__name__)


class SandboxEnvironmentService(SandboxManagementInterface):
    """Service for managing sandbox environments."""
    
    def __init__(self):
        self.sandbox_manager = sandbox_manager
        self.logger_utils = LoggingUtilities()
        self.validator = ValidationUtilities()

    def create_environment(self) -> Dict[str, Any]:
        """
        Create a new Docker sandbox environment for the user session.
        This creates a new React container where the AI-generated code will run.
        """
        self.logger_utils.log_operation_start("Create Environment", "new")
        
        try:
            result = self.sandbox_manager.create_app_environment()
            
            if result and result.get("sandbox_id"):
                self.logger_utils.log_operation_success(
                    "Create Environment", 
                    result["sandbox_id"], 
                    url=result.get("url", "")
                )
            else:
                logger.warning("Environment creation returned unexpected result format")
            
            return result
            
        except Exception as e:
            self.logger_utils.log_operation_failure("Create Environment", "new", e)
            return {
                "status": "error", 
                "message": f"Failed to create sandbox: {str(e)}"
            }

    def cleanup_environment(self, sandbox_id: str) -> None:
        """Clean up the Docker sandbox container."""
        if not self.validator.validate_sandbox_id(sandbox_id):
            raise ValueError("Invalid sandbox ID")
        
        self.logger_utils.log_operation_start("Cleanup Environment", sandbox_id)
        
        try:
            self.sandbox_manager.cleanup_sandbox(sandbox_id)
            self.logger_utils.log_operation_success("Cleanup Environment", sandbox_id)
            
        except Exception as e:
            self.logger_utils.log_operation_failure("Cleanup Environment", sandbox_id, e)
            raise

    def get_environment_url(self, sandbox_id: str) -> str:
        """Get the URL for accessing the sandbox application."""
        if not self.validator.validate_sandbox_id(sandbox_id):
            logger.error(f"Invalid sandbox ID: {sandbox_id}")
            return ""
        
        try:
            url = self.sandbox_manager.container_urls.get(sandbox_id, "")
            logger.debug(f"Retrieved URL for sandbox {sandbox_id}: {url}")
            return url
            
        except Exception as e:
            self.logger_utils.log_operation_failure("Get Environment URL", sandbox_id, e)
            return ""

    def list_active_environments(self) -> List[str]:
        """List all active sandbox IDs."""
        try:
            active_sandboxes = list(self.sandbox_manager.containers.keys())
            logger.info(f"Found {len(active_sandboxes)} active sandboxes")
            return active_sandboxes
            
        except Exception as e:
            logger.error(f"Error listing active sandboxes: {e}")
            return []

    def get_environment_status(self, sandbox_id: str) -> Dict[str, Any]:
        """Get detailed status information about a sandbox environment."""
        if not self.validator.validate_sandbox_id(sandbox_id):
            return {"status": "error", "message": "Invalid sandbox ID"}
        
        try:
            status_info = {
                "sandbox_id": sandbox_id,
                "exists": False,
                "url": "",
                "container_info": {}
            }
            
            if hasattr(self.sandbox_manager, 'containers'):
                status_info["exists"] = sandbox_id in self.sandbox_manager.containers
                
                if status_info["exists"]:
                    container = self.sandbox_manager.containers[sandbox_id]
                    status_info["container_info"] = {
                        "id": getattr(container, 'id', 'N/A'),
                        "status": getattr(container, 'status', 'N/A'),
                        "name": getattr(container, 'name', 'N/A')
                    }
                    status_info["url"] = self.get_environment_url(sandbox_id)
            
            return status_info
            
        except Exception as e:
            logger.error(f"Error getting environment status for {sandbox_id}: {e}")
            return {
                "status": "error", 
                "message": f"Failed to get status: {str(e)}"
            }

    def verify_environment_health(self, sandbox_id: str) -> Dict[str, Any]:
        """Verify that a sandbox environment is healthy and responsive."""
        if not self.validator.validate_sandbox_id(sandbox_id):
            return {"healthy": False, "message": "Invalid sandbox ID"}
        
        try:
            # Check if container exists and is running
            status = self.get_environment_status(sandbox_id)
            
            if not status.get("exists"):
                return {"healthy": False, "message": "Container does not exist"}
            
            # Additional health checks could be added here
            # For example, checking if the web server is responsive
            
            return {
                "healthy": True, 
                "message": "Environment is healthy",
                "details": status
            }
            
        except Exception as e:
            logger.error(f"Error checking environment health for {sandbox_id}: {e}")
            return {
                "healthy": False, 
                "message": f"Health check failed: {str(e)}"
            }
