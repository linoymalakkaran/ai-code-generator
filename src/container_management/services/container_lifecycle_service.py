"""
Container Lifecycle Service
Handles Docker container creation, management, and lifecycle
"""

import logging
from typing import Dict, Optional, Any
from ..interfaces.container_interfaces import IContainerLifecycle
from .docker_client_service import DockerClientService

logger = logging.getLogger(__name__)


class ContainerLifecycleService(IContainerLifecycle):
    """Service for managing Docker container lifecycle"""
    
    def __init__(self):
        self.docker_client_service = DockerClientService()
    
    def create_container(self, session_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new Docker container for a session"""
        try:
            client = self.docker_client_service.get_client()
            
            # Extract configuration
            image = config.get('image', 'node:18-alpine')
            ports = config.get('ports', {})
            volumes = config.get('volumes', {})
            environment = config.get('environment', {})
            working_dir = config.get('working_dir', '/app')
            command = config.get('command', 'tail -f /dev/null')
            
            container_name = f"session-{session_id}"
            
            # Create and start the container
            container = client.containers.run(
                image,
                command=command,
                detach=True,
                name=container_name,
                ports=ports,
                volumes=volumes,
                working_dir=working_dir,
                environment=environment,
                remove=False  # Don't auto-remove to allow inspection
            )
            
            logger.info(f"✅ Created container {container.name} for session {session_id}")
            
            return {
                'status': 'success',
                'container_id': container.id,
                'container_name': container.name,
                'short_id': container.short_id,
                'image': image,
                'created': container.attrs['Created']
            }
            
        except Exception as e:
            logger.error(f"❌ Error creating container for session {session_id}: {e}")
            return {
                'status': 'error',
                'message': str(e)
            }
    
    def start_container(self, container_id: str) -> bool:
        """Start a stopped container"""
        try:
            client = self.docker_client_service.get_client()
            container = client.containers.get(container_id)
            
            if container.status == 'running':
                logger.info(f"📝 Container {container_id} is already running")
                return True
            
            container.start()
            logger.info(f"▶️ Started container {container_id}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error starting container {container_id}: {e}")
            return False
    
    def stop_container(self, container_id: str) -> bool:
        """Stop a running container"""
        try:
            client = self.docker_client_service.get_client()
            container = client.containers.get(container_id)
            
            if container.status != 'running':
                logger.info(f"📝 Container {container_id} is not running")
                return True
            
            container.stop(timeout=10)
            logger.info(f"⏹️ Stopped container {container_id}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error stopping container {container_id}: {e}")
            return False
    
    def remove_container(self, container_id: str) -> bool:
        """Remove a container (stop first if running)"""
        try:
            client = self.docker_client_service.get_client()
            container = client.containers.get(container_id)
            
            # Stop if running
            if container.status == 'running':
                container.stop(timeout=10)
            
            # Remove the container
            container.remove()
            logger.info(f"🗑️ Removed container {container_id}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error removing container {container_id}: {e}")
            return False
    
    def get_container_status(self, container_id: str) -> Optional[str]:
        """Get the current status of a container"""
        try:
            client = self.docker_client_service.get_client()
            container = client.containers.get(container_id)
            container.reload()  # Refresh status
            return container.status
            
        except Exception as e:
            logger.error(f"❌ Error getting container status {container_id}: {e}")
            return None
    
    def get_container_info(self, container_id: str) -> Optional[Dict[str, Any]]:
        """Get detailed container information"""
        try:
            client = self.docker_client_service.get_client()
            container = client.containers.get(container_id)
            container.reload()
            
            return {
                'id': container.id,
                'short_id': container.short_id,
                'name': container.name,
                'status': container.status,
                'image': container.image.tags[0] if container.image.tags else 'unknown',
                'created': container.attrs['Created'],
                'ports': container.attrs['NetworkSettings']['Ports'],
                'state': container.attrs['State']
            }
            
        except Exception as e:
            logger.error(f"❌ Error getting container info {container_id}: {e}")
            return None
    
    def execute_command(self, container_id: str, command: str, workdir: str = None) -> Dict[str, Any]:
        """Execute a command in a container"""
        try:
            client = self.docker_client_service.get_client()
            container = client.containers.get(container_id)
            
            if container.status != 'running':
                return {
                    'status': 'error',
                    'message': f'Container {container_id} is not running'
                }
            
            # Execute command
            exec_result = container.exec_run(
                command,
                workdir=workdir,
                detach=False
            )
            
            return {
                'status': 'success',
                'exit_code': exec_result.exit_code,
                'output': exec_result.output.decode('utf-8') if exec_result.output else ''
            }
            
        except Exception as e:
            logger.error(f"❌ Error executing command in container {container_id}: {e}")
            return {
                'status': 'error',
                'message': str(e)
            }
