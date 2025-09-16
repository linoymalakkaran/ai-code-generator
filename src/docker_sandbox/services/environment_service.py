"""
Environment Management Service
Handles creation and management of development environments
"""

import uuid
import asyncio
import socket
from typing import Dict, Any, Optional
from ..interfaces.docker_interfaces import IEnvironmentManager
from .docker_client_service import DockerClientService
from .image_service import ImageManagerService


class EnvironmentManagerService(IEnvironmentManager):
    """Service for managing development environments"""
    
    def __init__(self):
        self.client_service = DockerClientService()
        self.image_service = ImageManagerService()
        self.containers = {}
        self.container_urls = {}
    
    async def create_environment(self) -> Dict[str, Any]:
        """Create a new React app environment in a Docker container"""
        print("🏗️ Creating Docker-based app environment...")
        
        # Generate unique identifiers
        sandbox_id = str(uuid.uuid4())
        container_name = f"adp-sandbox-{sandbox_id}"
        image_tag = "adp-sandbox:latest"
        
        try:
            # Ensure sandbox image exists
            if not self.image_service.image_exists(image_tag):
                print("📦 Building sandbox image...")
                dockerfile_content = self.image_service.get_default_dockerfile_content()
                if not self.image_service.build_image(dockerfile_content, image_tag):
                    raise RuntimeError("Failed to build sandbox image")
            else:
                print("📦 Using existing sandbox image...")
            
            # Find available port
            port = self._find_available_port()
            
            # Create and start container
            client = self.client_service.get_client()
            container = client.containers.run(
                image_tag,
                name=container_name,
                ports={'3000/tcp': port},
                detach=True,
                remove=True  # Auto-remove when stopped
            )
            
            # Wait for container to be ready
            await asyncio.sleep(5)
            
            url = f"http://localhost:{port}"
            
            # Store container references
            self.containers[sandbox_id] = container
            self.container_urls[sandbox_id] = url
            
            print(f"✅ React app created and started successfully! Access it at: {url}")
            
            return {
                "url": url,
                "sandbox_id": sandbox_id,
                "port": port,
                "container_id": container.id,
                "container_name": container_name
            }
            
        except Exception as e:
            print(f"❌ Error creating app environment: {e}")
            raise
    
    def get_environment_url(self, sandbox_id: str) -> Optional[str]:
        """Get environment URL for sandbox"""
        # First try to get from in-memory mapping
        url = self.container_urls.get(sandbox_id)
        if url:
            return url
        
        # If not found in memory, try to construct URL from container
        try:
            container = self.get_container(sandbox_id)
            if container:
                # Get port mapping from container
                port_bindings = container.attrs.get('NetworkSettings', {}).get('Ports', {})
                if '3000/tcp' in port_bindings:
                    host_ports = port_bindings['3000/tcp']
                    if host_ports:
                        host_port = host_ports[0]['HostPort']
                        url = f"http://localhost:{host_port}"
                        # Cache it for future use
                        self.container_urls[sandbox_id] = url
                        print(f"✅ Constructed URL {url} for sandbox {sandbox_id}")
                        return url
        except Exception as e:
            print(f"❌ Error getting environment URL for sandbox {sandbox_id}: {e}")
        
        return None
    
    def get_container(self, sandbox_id: str):
        """Get container instance for sandbox"""
        # First try to get from in-memory mapping
        container = self.containers.get(sandbox_id)
        if container:
            return container
        
        # If not found in memory, try to find by container name from Docker
        try:
            container_name = f"adp-sandbox-{sandbox_id}"
            client = self.client_service.get_client()
            
            # Try to get container by name
            try:
                container = client.containers.get(container_name)
                if container and container.status == 'running':
                    # Cache it in memory for future use
                    self.containers[sandbox_id] = container
                    print(f"✅ Found container {container_name} from Docker and cached it")
                    return container
                else:
                    print(f"⚠️ Container {container_name} exists but is not running (status: {container.status if container else 'not found'})")
            except Exception as e:
                print(f"⚠️ Container {container_name} not found in Docker: {e}")
                
        except Exception as e:
            print(f"❌ Error looking up container for sandbox {sandbox_id}: {e}")
        
        return None
    
    def cleanup_environment(self, sandbox_id: str) -> bool:
        """Clean up environment resources"""
        try:
            container = self.containers.get(sandbox_id)
            if container:
                try:
                    container.stop()
                    container.remove()
                except Exception as e:
                    print(f"⚠️ Error during container cleanup: {e}")
                finally:
                    # Remove from tracking dictionaries
                    if sandbox_id in self.containers:
                        del self.containers[sandbox_id]
                    if sandbox_id in self.container_urls:
                        del self.container_urls[sandbox_id]
            
            print(f"🗑️ Environment {sandbox_id} cleaned up")
            return True
            
        except Exception as e:
            print(f"❌ Error cleaning up environment {sandbox_id}: {e}")
            return False
    
    def _find_available_port(self) -> int:
        """Find an available port for the container"""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(('', 0))
            return s.getsockname()[1]
