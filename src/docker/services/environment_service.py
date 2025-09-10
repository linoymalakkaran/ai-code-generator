"""
Environment Management Service
Handles creation and management of development environments
"""

import uuid
import time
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
    
    def create_environment(self) -> Dict[str, Any]:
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
            time.sleep(5)
            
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
        return self.container_urls.get(sandbox_id)
    
    def get_container(self, sandbox_id: str):
        """Get container instance for sandbox"""
        return self.containers.get(sandbox_id)
    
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
