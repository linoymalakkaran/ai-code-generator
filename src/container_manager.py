"""
Container Manager Facade
Provides a simplified interface for all container management operations while maintaining backward compatibility.
This is the main entry point that replaces the original container_manager.py functionality.
"""

import logging
from typing import Dict, Optional, Any, List
from container_management.managers.container_management_facade import ContainerManagementFacade

logger = logging.getLogger(__name__)


class ContainerManagerFacade:
    """
    Main facade class that provides a unified interface for all container management operations.
    Implements Facade Pattern to simplify complex subsystem interactions.
    Maintains backward compatibility with the original container_manager.py interface.
    """
    
    def __init__(self):
        self.management_facade = ContainerManagementFacade()
        self.active_containers = {}  # For backward compatibility
        self.base_image = "node:18-alpine"  # For backward compatibility
        logger.info("🎭 ContainerManagerFacade initialized")
    
    # Main Operations (Backward Compatible Interface)
    def create_session_container(self, session_id: str) -> Dict[str, Any]:
        """Create a new Docker container for a user session"""
        try:
            result = self.management_facade.create_session_container(session_id)
            
            # Update active_containers for backward compatibility
            if result['status'] == 'success':
                self.active_containers[session_id] = {
                    'container_id': result['container_id'],
                    'container_name': result['container_name'],
                    'port': result['port'],
                    'session_dir': result['session_dir'],
                    'url': result['url'],
                    'status': result['status']
                }
            
            return result
            
        except Exception as e:
            logger.error(f"❌ Error in create_session_container: {e}")
            return {
                'status': 'error',
                'message': str(e)
            }
    
    def write_files_to_container(self, session_id: str, files: Dict[str, str]) -> Dict[str, Any]:
        """Write generated files to the session container"""
        return self.management_facade.write_files_to_container(session_id, files)
    
    def get_container_info(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get information about a session container"""
        return self.management_facade.get_container_info(session_id)
    
    def stop_container(self, session_id: str) -> Dict[str, Any]:
        """Stop and remove a session container"""
        result = self.management_facade.stop_container(session_id)
        
        # Update active_containers for backward compatibility
        if result['status'] == 'success' and session_id in self.active_containers:
            del self.active_containers[session_id]
        
        return result
    
    def list_active_containers(self) -> Dict[str, Any]:
        """List all active session containers"""
        result = self.management_facade.list_active_containers()
        
        # Update active_containers for backward compatibility
        self.active_containers = result['containers']
        
        return result
    
    def cleanup_all_containers(self):
        """Stop and remove all session containers"""
        result = self.management_facade.cleanup_all_containers()
        
        # Clear active_containers for backward compatibility
        self.active_containers.clear()
        
        return result
    
    # Extended Functionality (New Features)
    def create_typed_container(self, session_id: str, project_type: str) -> Dict[str, Any]:
        """Create a container with a specific project type"""
        return self.management_facade.create_session_container(session_id, project_type)
    
    def get_session_files(self, session_id: str) -> List[str]:
        """Get list of files in session"""
        return self.management_facade.get_session_files(session_id)
    
    def read_session_files(self, session_id: str, file_paths: List[str]) -> Dict[str, str]:
        """Read specific files from session"""
        return self.management_facade.read_session_files(session_id, file_paths)
    
    def delete_session_files(self, session_id: str, file_paths: List[str]) -> Dict[str, Any]:
        """Delete specific files from session"""
        return self.management_facade.delete_session_files(session_id, file_paths)
    
    def get_environment_info(self, session_id: str) -> Dict[str, Any]:
        """Get environment information for session"""
        return self.management_facade.get_environment_info(session_id)
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system status"""
        return self.management_facade.get_system_status()
    
    # Health Check Operations
    def health_check(self) -> Dict[str, Any]:
        """Comprehensive health check"""
        status = self.get_system_status()
        status.update({
            "facade_status": "healthy",
            "total_services": 6,  # All initialized services
            "backward_compatibility": True
        })
        return status
    
    # Backward Compatibility Properties
    @property
    def docker_client(self):
        """Get Docker client for backward compatibility"""
        return self.management_facade.docker_client_service.get_client()
    
    # Private methods for backward compatibility
    def _create_base_project(self, session_dir):
        """Create base project (backward compatibility)"""
        return self.management_facade.project_service.create_base_project(session_dir)
    
    def _setup_container_environment(self, container):
        """Setup container environment (backward compatibility)"""
        return self.management_facade.environment_service.setup_node_environment(container)
    
    def _get_available_port(self) -> int:
        """Get available port (backward compatibility)"""
        return self.management_facade.port_service.get_available_port()


# Global facade instance (Singleton pattern)
_container_facade = None

def get_container_facade() -> ContainerManagerFacade:
    """Get the global container facade instance (Singleton)"""
    global _container_facade
    if _container_facade is None:
        _container_facade = ContainerManagerFacade()
    return _container_facade


# Backward Compatibility Class
class ContainerManager(ContainerManagerFacade):
    """
    Backward compatibility class that maintains the exact same interface as the original ContainerManager.
    This class inherits from ContainerManagerFacade and provides the same API.
    """
    
    def __init__(self):
        super().__init__()
        logger.info("🔄 ContainerManager (backward compatibility) initialized")


# Global container manager instance for backward compatibility
container_manager = get_container_facade()

# Alternative access patterns
def get_container_manager() -> ContainerManager:
    """Get container manager instance"""
    return ContainerManager()

def create_session_container(session_id: str) -> Dict[str, Any]:
    """Create session container (function-level access)"""
    return get_container_facade().create_session_container(session_id)

def write_files_to_container(session_id: str, files: Dict[str, str]) -> Dict[str, Any]:
    """Write files to container (function-level access)"""
    return get_container_facade().write_files_to_container(session_id, files)

def stop_container(session_id: str) -> Dict[str, Any]:
    """Stop container (function-level access)"""
    return get_container_facade().stop_container(session_id)
