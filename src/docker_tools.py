"""
Docker Tools Facade
Provides a simplified interface for all Docker operations while maintaining backward compatibility.
This is the main entry point that replaces the original docker_tools.py functionality.
"""

from typing import Dict, Tuple, Optional, Any
from docker_sandbox.managers.sandbox_manager import DockerSandboxManager
from docker_sandbox.factories.sandbox_factory import DockerSandboxFactory, SandboxType

# Constants for backward compatibility
DEFAULT_CODE_PATH = "/app/src"
DEFAULT_PROJECT_ROOT = "/app"


class DockerToolsFacade:
    """
    Main facade class that provides a unified interface for all Docker operations.
    Implements Facade Pattern to simplify complex subsystem interactions.
    Maintains backward compatibility with the original docker_tools.py interface.
    """
    
    def __init__(self):
        self.sandbox_manager = DockerSandboxManager()
        self.sandbox_factory = DockerSandboxFactory()
        print("🎭 DockerToolsFacade initialized with all services")
    
    # Main Environment Operations (Backward Compatible Interface)
    def create_app_environment(self) -> Dict[str, Any]:
        """Create a new React app environment in a Docker container"""
        return self.sandbox_manager.create_app_environment()
    
    def load_code(self, sandbox_id: str) -> Tuple[Dict[str, str], str]:
        """Load code from the sandbox container"""
        return self.sandbox_manager.load_code(sandbox_id)
    
    def edit_code(self, sandbox_id: str, code_map: Dict[str, str]) -> Dict[str, Any]:
        """Edit code in the sandbox container"""
        return self.sandbox_manager.edit_code(sandbox_id, code_map)
    
    def create_project_zip(self, sandbox_id: str) -> bytes:
        """Create a ZIP file of the project from the Docker container"""
        return self.sandbox_manager.create_project_zip(sandbox_id)
    
    def cleanup_sandbox(self, sandbox_id: str) -> bool:
        """Clean up sandbox container"""
        return self.sandbox_manager.cleanup_sandbox(sandbox_id)
    
    # Container Management Operations
    def get_container_by_id(self, container_id: str):
        """Get container by ID if it exists and is running"""
        return self.sandbox_manager.get_container_by_id(container_id)
    
    def is_container_running(self, container_id: str) -> bool:
        """Check if a container is currently running"""
        return self.sandbox_manager.is_container_running(container_id)
    
    def start_existing_container(self, container_id: str) -> Tuple[bool, str]:
        """Start an existing container and return success status and URL"""
        return self.sandbox_manager.start_existing_container(container_id)
    
    def stop_container(self, container_id: str) -> bool:
        """Stop a running container"""
        return self.sandbox_manager.stop_container(container_id)
    
    # Extended Functionality (New Features)
    def create_typed_sandbox(self, sandbox_type: str, **kwargs) -> Dict[str, Any]:
        """Create a sandbox of a specific type using the factory"""
        try:
            # Convert string to enum
            sandbox_enum = SandboxType(sandbox_type.lower().replace('-', '_'))
            return self.sandbox_factory.create_sandbox(sandbox_enum, **kwargs)
        except ValueError:
            raise ValueError(f"Unsupported sandbox type: {sandbox_type}")
    
    def get_supported_sandbox_types(self) -> list:
        """Get list of supported sandbox types"""
        return self.sandbox_factory.get_supported_types()
    
    def get_sandbox_type_info(self, sandbox_type: str) -> Dict[str, str]:
        """Get information about a specific sandbox type"""
        try:
            sandbox_enum = SandboxType(sandbox_type.lower().replace('-', '_'))
            return self.sandbox_factory.get_type_info(sandbox_enum)
        except ValueError:
            return {"name": "Unknown", "description": "Unsupported sandbox type"}
    
    def get_environment_url(self, sandbox_id: str) -> Optional[str]:
        """Get environment URL for sandbox"""
        return self.sandbox_manager.get_environment_url(sandbox_id)
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system status"""
        return self.sandbox_manager.get_system_status()
    
    def cleanup_all_environments(self) -> Dict[str, bool]:
        """Clean up all active environments"""
        return self.sandbox_manager.cleanup_all_environments()
    
    # Health Check Operations
    def is_docker_available(self) -> bool:
        """Check if Docker is available"""
        return self.sandbox_manager.is_docker_available()
    
    def health_check(self) -> Dict[str, Any]:
        """Comprehensive health check"""
        status = self.get_system_status()
        status.update({
            "facade_status": "healthy",
            "total_services": 6,  # All initialized services
            "factory_types": len(self.get_supported_sandbox_types())
        })
        return status


# Global facade instance (Singleton pattern)
_docker_facade = None

def get_docker_facade() -> DockerToolsFacade:
    """Get the global Docker facade instance (Singleton)"""
    global _docker_facade
    if _docker_facade is None:
        _docker_facade = DockerToolsFacade()
    return _docker_facade


# Backward Compatibility Functions
# These maintain the exact same interface as the original docker_tools.py

def create_app_environment() -> Dict[str, Any]:
    """Create a new React app environment in a Docker container"""
    return get_docker_facade().create_app_environment()

def load_code(sandbox_id: str) -> Tuple[Dict[str, str], str]:
    """Load code from the sandbox container"""
    return get_docker_facade().load_code(sandbox_id)

def edit_code(sandbox_id: str, code_map: Dict[str, str]) -> Dict[str, Any]:
    """Edit code in the sandbox container"""
    return get_docker_facade().edit_code(sandbox_id, code_map)

def create_project_zip(sandbox_id: str) -> bytes:
    """Create a ZIP file of the project from the Docker container"""
    return get_docker_facade().create_project_zip(sandbox_id)

def cleanup_sandbox(sandbox_id: str) -> bool:
    """Clean up sandbox container"""
    return get_docker_facade().cleanup_sandbox(sandbox_id)

def get_container_by_id(container_id: str):
    """Get container by ID if it exists and is running"""
    return get_docker_facade().get_container_by_id(container_id)

def is_container_running(container_id: str) -> bool:
    """Check if a container is currently running"""
    return get_docker_facade().is_container_running(container_id)

def start_existing_container(container_id: str) -> Tuple[bool, str]:
    """Start an existing container and return success status and URL"""
    return get_docker_facade().start_existing_container(container_id)

def stop_container(container_id: str) -> bool:
    """Stop a running container"""
    return get_docker_facade().stop_container(container_id)


# New Global Instance for Direct Access (Maintains compatibility with existing tools.py)
sandbox_manager = get_docker_facade().sandbox_manager
