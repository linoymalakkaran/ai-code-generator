"""
Docker Sandbox Manager
Main manager class that orchestrates all Docker operations using Facade Pattern
"""

from typing import Dict, Tuple, Optional, Any
from ..services.docker_client_service import DockerClientService
from ..services.container_service import ContainerManagerService
from ..services.image_service import ImageManagerService
from ..services.environment_service import EnvironmentManagerService
from ..services.code_service import CodeManagerService
from ..services.archive_service import ArchiveManagerService


class DockerSandboxManager:
    """
    Facade class that provides a unified interface for all Docker sandbox operations.
    Implements Facade Pattern to simplify complex subsystem interactions.
    """
    
    def __init__(self):
        # Initialize services
        self.client_service = DockerClientService()
        self.container_service = ContainerManagerService()
        self.image_service = ImageManagerService()
        self.environment_service = EnvironmentManagerService()
        
        # Services that depend on environment service
        self.code_service = CodeManagerService(self.environment_service)
        self.archive_service = ArchiveManagerService(self.environment_service)
        
        print("🚀 DockerSandboxManager initialized with all services")
    
    # Environment Management Methods
    def create_app_environment(self) -> Dict[str, Any]:
        """Create a new React app environment in a Docker container"""
        import asyncio
        try:
            # Try to get the current event loop
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # If we're already in an async context, we need to use run_in_executor
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as executor:
                    future = executor.submit(asyncio.run, self.environment_service.create_environment())
                    return future.result()
            else:
                # If no loop is running, we can use asyncio.run
                return asyncio.run(self.environment_service.create_environment())
        except RuntimeError:
            # If there's no event loop, create a new one
            return asyncio.run(self.environment_service.create_environment())
    
    def get_environment_url(self, sandbox_id: str) -> Optional[str]:
        """Get environment URL for sandbox"""
        return self.environment_service.get_environment_url(sandbox_id)
    
    def cleanup_sandbox(self, sandbox_id: str) -> bool:
        """Clean up sandbox environment"""
        return self.environment_service.cleanup_environment(sandbox_id)
    
    # Container Management Methods
    def get_container_by_id(self, container_id: str):
        """Get container by ID if it exists"""
        return self.container_service.get_container_by_id(container_id)
    
    def is_container_running(self, container_id: str) -> bool:
        """Check if a container is currently running"""
        return self.container_service.is_container_running(container_id)
    
    def start_existing_container(self, container_id: str) -> Tuple[bool, str]:
        """Start an existing container and return success status and URL"""
        return self.container_service.start_container(container_id)
    
    def stop_container(self, container_id: str) -> bool:
        """Stop a running container"""
        return self.container_service.stop_container(container_id)
    
    # Code Management Methods
    def load_code(self, sandbox_id: str) -> Tuple[Dict[str, str], str]:
        """Load code from the sandbox container"""
        return self.code_service.load_code(sandbox_id)
    
    def edit_code(self, sandbox_id: str, code_map: Dict[str, str]) -> Dict[str, Any]:
        """Edit code in the sandbox container"""
        return self.code_service.edit_code(sandbox_id, code_map)
    
    # Archive Management Methods
    def create_project_zip(self, sandbox_id: str) -> bytes:
        """Create a ZIP file of the project from the Docker container"""
        return self.archive_service.create_project_zip(sandbox_id)
    
    # Image Management Methods
    def build_image(self, dockerfile_content: str, tag: str) -> bool:
        """Build Docker image from Dockerfile content"""
        return self.image_service.build_image(dockerfile_content, tag)
    
    def image_exists(self, image_name: str) -> bool:
        """Check if Docker image exists"""
        return self.image_service.image_exists(image_name)
    
    # Health Check Methods
    def is_docker_available(self) -> bool:
        """Check if Docker is available"""
        return self.client_service.is_available()
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system status"""
        return {
            "docker_available": self.client_service.is_available(),
            "active_environments": len(self.environment_service.containers),
            "active_containers": list(self.environment_service.containers.keys()),
            "container_urls": dict(self.environment_service.container_urls)
        }
    
    # Batch Operations
    def cleanup_all_environments(self) -> Dict[str, bool]:
        """Clean up all active environments"""
        results = {}
        
        # Get copy of keys to avoid modification during iteration
        sandbox_ids = list(self.environment_service.containers.keys())
        
        for sandbox_id in sandbox_ids:
            try:
                results[sandbox_id] = self.cleanup_sandbox(sandbox_id)
            except Exception as e:
                print(f"❌ Error cleaning up {sandbox_id}: {e}")
                results[sandbox_id] = False
        
        return results
