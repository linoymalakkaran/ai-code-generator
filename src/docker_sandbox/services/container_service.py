"""
Container Management Service
Handles Docker container lifecycle operations
"""

from typing import Optional, Tuple, Any
import docker as docker_lib
from ..interfaces.docker_interfaces import IContainerManager
from .docker_client_service import DockerClientService


class ContainerManagerService(IContainerManager):
    """Service for managing Docker container lifecycle"""
    
    def __init__(self):
        self.client_service = DockerClientService()
    
    def get_container_by_id(self, container_id: str) -> Optional[Any]:
        """Get container by ID if it exists"""
        try:
            client = self.client_service.get_client()
            container = client.containers.get(container_id)
            return container
        except docker_lib.errors.NotFound:
            print(f"📝 Container {container_id} not found")
            return None
        except Exception as e:
            print(f"❌ Error getting container {container_id}: {e}")
            return None
    
    def is_container_running(self, container_id: str) -> bool:
        """Check if a container is currently running"""
        container = self.get_container_by_id(container_id)
        if container:
            container.reload()  # Refresh container state
            return container.status == 'running'
        return False
    
    def start_container(self, container_id: str) -> Tuple[bool, str]:
        """Start an existing container and return success status and URL"""
        try:
            container = self.get_container_by_id(container_id)
            if not container:
                return False, "Container not found"
            
            # Check if already running
            container.reload()
            if container.status == 'running':
                url = self._get_container_url(container)
                if url:
                    print(f"✅ Container {container_id} already running at {url}")
                    return True, url
                else:
                    print(f"⚠️ Container {container_id} running but no port mapping found")
                    return False, "No port mapping found"
            
            # Start the container if stopped
            print(f"🚀 Starting existing container {container_id}...")
            container.start()
            
            # Wait for container to be fully running
            container.reload()
            if container.status == 'running':
                url = self._get_container_url(container)
                if url:
                    print(f"✅ Container {container_id} started successfully at {url}")
                    return True, url
                else:
                    print(f"⚠️ Container {container_id} started but no port mapping found")
                    return False, "No port mapping found"
            
            return False, "Failed to start container"
            
        except Exception as e:
            error_msg = f"Error starting container {container_id}: {e}"
            print(f"❌ {error_msg}")
            return False, error_msg
    
    def stop_container(self, container_id: str) -> bool:
        """Stop a running container"""
        try:
            container = self.get_container_by_id(container_id)
            if container:
                container.reload()
                if container.status == 'running':
                    container.stop()
                    print(f"🛑 Stopped container {container_id}")
                    return True
                else:
                    print(f"📝 Container {container_id} is not running")
                    return True  # Already stopped
            return False
        except Exception as e:
            print(f"❌ Error stopping container {container_id}: {e}")
            return False
    
    def cleanup_container(self, container_id: str) -> bool:
        """Clean up container resources"""
        try:
            container = self.get_container_by_id(container_id)
            if container:
                try:
                    container.stop()
                    container.remove()
                    print(f"🗑️ Cleaned up container {container_id}")
                    return True
                except Exception as e:
                    print(f"⚠️ Error during cleanup of {container_id}: {e}")
                    return False
            return True  # Container doesn't exist, consider it cleaned up
        except Exception as e:
            print(f"❌ Error cleaning up container {container_id}: {e}")
            return False
    
    def _get_container_url(self, container: Any) -> Optional[str]:
        """Extract URL from container port mapping"""
        try:
            ports = container.attrs['NetworkSettings']['Ports']
            if '3000/tcp' in ports and ports['3000/tcp']:
                host_port = ports['3000/tcp'][0]['HostPort']
                return f"http://localhost:{host_port}"
        except (KeyError, IndexError, TypeError):
            pass
        return None
