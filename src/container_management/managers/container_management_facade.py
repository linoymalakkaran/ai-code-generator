"""
Container Management Facade
Main manager class that orchestrates all container operations using Facade Pattern
"""

import logging
from datetime import datetime
from typing import Dict, Optional, Any, List
from ..services.docker_client_service import DockerClientService
from ..services.container_lifecycle_service import ContainerLifecycleService
from ..services.port_manager_service import PortManagerService
from ..services.project_structure_service import ProjectStructureService
from ..services.file_manager_service import FileManagerService
from ..services.environment_setup_service import EnvironmentSetupService
from ..services.session_manager_service import SessionManagerService

logger = logging.getLogger(__name__)


class ContainerManagementFacade:
    """
    Facade class that provides a unified interface for all container management operations.
    Implements Facade Pattern to simplify complex subsystem interactions.
    """
    
    def __init__(self):
        # Initialize all services
        self.docker_client_service = DockerClientService()
        self.container_service = ContainerLifecycleService()
        self.port_service = PortManagerService()
        self.project_service = ProjectStructureService()
        self.file_service = FileManagerService()
        self.environment_service = EnvironmentSetupService()
        self.session_service = SessionManagerService()
        
        logger.info("🚀 ContainerManagementFacade initialized with all services")
    
    # Main Session Operations (Backward Compatible Interface)
    def create_session_container(self, session_id: str, project_type: str = "react-vite") -> Dict[str, Any]:
        """Create a new Docker container for a user session"""
        try:
            logger.info(f"🏗️ Creating session container for {session_id} (type: {project_type})")
            
            # Create session directory
            if not self.file_service.create_session_directory(session_id):
                return {
                    'status': 'error',
                    'message': 'Failed to create session directory'
                }
            
            session_dir = self.file_service.get_session_directory(session_id)
            
            # Create project structure
            if not self.project_service.create_base_project(session_dir, project_type):
                return {
                    'status': 'error',
                    'message': 'Failed to create project structure'
                }
            
            # Get available port
            try:
                port = self.port_service.get_available_port()
                self.port_service.reserve_port(port, session_id)
            except Exception as e:
                return {
                    'status': 'error',
                    'message': f'No available ports: {e}'
                }
            
            # Create container configuration
            container_config = {
                'image': 'node:18-alpine',
                'ports': {'5173/tcp': port},
                'volumes': {
                    str(session_dir.absolute()): {'bind': '/app', 'mode': 'rw'}
                },
                'working_dir': '/app',
                'environment': {
                    'NODE_ENV': 'development'
                },
                'command': 'tail -f /dev/null'  # Keep container running
            }
            
            # Create container
            container_result = self.container_service.create_container(session_id, container_config)
            
            if container_result['status'] != 'success':
                # Cleanup on failure
                self.port_service.release_port(port)
                self.file_service.delete_session_directory(session_id)
                return container_result
            
            container_id = container_result['container_id']
            container_name = container_result['container_name']
            
            # Get container object for environment setup
            client = self.docker_client_service.get_client()
            container = client.containers.get(container_id)
            
            # Setup environment
            setup_success = True
            if not self.environment_service.setup_node_environment(container):
                logger.warning(f"⚠️ Node.js environment setup failed for {session_id}")
                setup_success = False
            
            if not self.environment_service.install_dependencies(container):
                logger.warning(f"⚠️ Dependency installation failed for {session_id}")
                setup_success = False
            
            if not self.environment_service.start_dev_server(container):
                logger.warning(f"⚠️ Dev server start failed for {session_id}")
                setup_success = False
            
            # Create session info
            session_info = {
                'container_id': container_id,
                'container_name': container_name,
                'port': port,
                'session_dir': str(session_dir),
                'url': f'http://localhost:{port}',
                'status': 'running' if setup_success else 'degraded',
                'project_type': project_type,
                'created_at': datetime.now().isoformat(),
                'setup_complete': setup_success
            }
            
            # Store session
            self.session_service.create_session(session_id, session_info)
            
            logger.info(f"✅ Created container for session {session_id} on port {port}")
            return {
                'status': 'success',
                **session_info
            }
            
        except Exception as e:
            logger.error(f"❌ Error creating container for session {session_id}: {e}")
            # Cleanup on error
            try:
                if 'port' in locals():
                    self.port_service.release_port(port)
                if 'container_id' in locals():
                    self.container_service.remove_container(container_id)
                self.file_service.delete_session_directory(session_id)
            except:
                pass
            
            return {
                'status': 'error',
                'message': str(e)
            }
    
    def write_files_to_container(self, session_id: str, files: Dict[str, str]) -> Dict[str, Any]:
        """Write generated files to the session container"""
        try:
            # Write files to session directory
            write_result = self.file_service.write_files(session_id, files)
            
            if write_result['status'] != 'success':
                return write_result
            
            # Get session info
            session_info = self.session_service.get_session(session_id)
            if not session_info:
                return {
                    'status': 'error',
                    'message': f'No active session for {session_id}'
                }
            
            # Restart dev server to pick up changes
            try:
                client = self.docker_client_service.get_client()
                container = client.containers.get(session_info['container_id'])
                
                if not self.environment_service.restart_dev_server(container):
                    logger.warning(f"⚠️ Failed to restart dev server for {session_id}")
            except Exception as e:
                logger.warning(f"⚠️ Error restarting dev server: {e}")
            
            # Add URL to response
            write_result['url'] = session_info.get('url')
            
            logger.info(f"✅ Wrote {write_result['successful_files']} files to session {session_id}")
            return write_result
            
        except Exception as e:
            logger.error(f"❌ Error writing files to container {session_id}: {e}")
            return {
                'status': 'error',
                'message': str(e)
            }
    
    def get_container_info(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get information about a session container"""
        return self.session_service.get_session(session_id)
    
    def stop_container(self, session_id: str) -> Dict[str, Any]:
        """Stop and remove a session container"""
        try:
            session_info = self.session_service.get_session(session_id)
            if not session_info:
                return {
                    'status': 'error',
                    'message': f'No active session for {session_id}'
                }
            
            container_id = session_info.get('container_id')
            port = session_info.get('port')
            
            # Stop and remove container
            if container_id:
                self.container_service.remove_container(container_id)
            
            # Release port
            if port:
                self.port_service.release_port(port)
            
            # Clean up session directory
            self.file_service.delete_session_directory(session_id)
            
            # Remove session
            self.session_service.delete_session(session_id)
            
            logger.info(f"✅ Stopped and removed container for session {session_id}")
            return {
                'status': 'success',
                'message': f'Container for session {session_id} stopped'
            }
            
        except Exception as e:
            logger.error(f"❌ Error stopping container for session {session_id}: {e}")
            return {
                'status': 'error',
                'message': str(e)
            }
    
    def list_active_containers(self) -> Dict[str, Any]:
        """List all active session containers"""
        sessions = self.session_service.list_sessions()
        return {
            'active_sessions': len(sessions),
            'containers': sessions
        }
    
    def cleanup_all_containers(self) -> Dict[str, int]:
        """Stop and remove all session containers"""
        sessions = self.session_service.list_sessions()
        cleaned_up = 0
        failed = 0
        
        for session_id in list(sessions.keys()):
            try:
                result = self.stop_container(session_id)
                if result['status'] == 'success':
                    cleaned_up += 1
                else:
                    failed += 1
            except Exception:
                failed += 1
        
        logger.info(f"🧹 Cleanup complete: {cleaned_up} cleaned up, {failed} failed")
        return {
            'cleaned_up': cleaned_up,
            'failed': failed,
            'total': len(sessions)
        }
    
    # Extended Functionality
    def get_session_files(self, session_id: str) -> List[str]:
        """Get list of files in session"""
        return self.file_service.list_session_files(session_id)
    
    def read_session_files(self, session_id: str, file_paths: List[str]) -> Dict[str, str]:
        """Read specific files from session"""
        return self.file_service.read_files(session_id, file_paths)
    
    def delete_session_files(self, session_id: str, file_paths: List[str]) -> Dict[str, Any]:
        """Delete specific files from session"""
        return self.file_service.delete_files(session_id, file_paths)
    
    def get_environment_info(self, session_id: str) -> Dict[str, Any]:
        """Get environment information for session"""
        try:
            session_info = self.session_service.get_session(session_id)
            if not session_info:
                return {'error': f'Session {session_id} not found'}
            
            client = self.docker_client_service.get_client()
            container = client.containers.get(session_info['container_id'])
            
            return self.environment_service.get_environment_info(container)
            
        except Exception as e:
            logger.error(f"❌ Error getting environment info for {session_id}: {e}")
            return {'error': str(e)}
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system status"""
        try:
            docker_status = self.docker_client_service.test_connection()
            port_status = self.port_service.get_port_status()
            session_count = self.session_service.get_session_count()
            
            return {
                'system_status': 'healthy' if docker_status['status'] == 'success' else 'degraded',
                'docker': docker_status,
                'ports': port_status,
                'sessions': {
                    'total_active': session_count,
                    'by_status': {
                        'running': len(self.session_service.get_sessions_by_status('running')),
                        'degraded': len(self.session_service.get_sessions_by_status('degraded'))
                    }
                },
                'services': {
                    'docker_client': self.docker_client_service.is_available(),
                    'file_manager': True,
                    'port_manager': True,
                    'project_service': True,
                    'environment_service': True,
                    'session_service': True
                }
            }
            
        except Exception as e:
            logger.error(f"❌ Error getting system status: {e}")
            return {
                'system_status': 'error',
                'error': str(e)
            }
