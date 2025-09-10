"""
Container Management Interfaces
Defines abstract interfaces for container operations using Strategy Pattern
"""

from abc import ABC, abstractmethod
from typing import Dict, Optional, Any, List
from pathlib import Path
import docker as docker_lib


class IDockerClient(ABC):
    """Interface for Docker client operations"""
    
    @abstractmethod
    def get_client(self) -> docker_lib.DockerClient:
        """Get Docker client instance"""
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        """Check if Docker is available"""
        pass


class IContainerLifecycle(ABC):
    """Interface for container lifecycle management"""
    
    @abstractmethod
    def create_container(self, session_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new container"""
        pass
    
    @abstractmethod
    def start_container(self, container_id: str) -> bool:
        """Start a container"""
        pass
    
    @abstractmethod
    def stop_container(self, container_id: str) -> bool:
        """Stop a container"""
        pass
    
    @abstractmethod
    def remove_container(self, container_id: str) -> bool:
        """Remove a container"""
        pass
    
    @abstractmethod
    def get_container_status(self, container_id: str) -> Optional[str]:
        """Get container status"""
        pass


class IProjectStructure(ABC):
    """Interface for project structure creation"""
    
    @abstractmethod
    def create_base_project(self, session_dir: Path, project_type: str) -> bool:
        """Create base project structure"""
        pass
    
    @abstractmethod
    def get_template_files(self, project_type: str) -> Dict[str, str]:
        """Get template files for project type"""
        pass


class IFileManager(ABC):
    """Interface for file operations"""
    
    @abstractmethod
    def write_files(self, session_id: str, files: Dict[str, str]) -> Dict[str, Any]:
        """Write files to session directory"""
        pass
    
    @abstractmethod
    def read_files(self, session_id: str, file_paths: List[str]) -> Dict[str, str]:
        """Read files from session directory"""
        pass
    
    @abstractmethod
    def delete_files(self, session_id: str, file_paths: List[str]) -> Dict[str, Any]:
        """Delete files from session directory"""
        pass


class IPortManager(ABC):
    """Interface for port management"""
    
    @abstractmethod
    def get_available_port(self, start_port: int = 3001, end_port: int = 4000) -> int:
        """Get an available port"""
        pass
    
    @abstractmethod
    def is_port_available(self, port: int) -> bool:
        """Check if port is available"""
        pass
    
    @abstractmethod
    def reserve_port(self, port: int, session_id: str) -> bool:
        """Reserve a port for a session"""
        pass
    
    @abstractmethod
    def release_port(self, port: int) -> bool:
        """Release a reserved port"""
        pass


class IEnvironmentSetup(ABC):
    """Interface for container environment setup"""
    
    @abstractmethod
    def setup_node_environment(self, container, work_dir: str) -> bool:
        """Setup Node.js environment in container"""
        pass
    
    @abstractmethod
    def install_dependencies(self, container, work_dir: str) -> bool:
        """Install project dependencies"""
        pass
    
    @abstractmethod
    def start_dev_server(self, container, work_dir: str) -> bool:
        """Start development server"""
        pass
    
    @abstractmethod
    def restart_dev_server(self, container, work_dir: str) -> bool:
        """Restart development server"""
        pass


class ISessionManager(ABC):
    """Interface for session management"""
    
    @abstractmethod
    def create_session(self, session_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new session"""
        pass
    
    @abstractmethod
    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get session information"""
        pass
    
    @abstractmethod
    def update_session(self, session_id: str, updates: Dict[str, Any]) -> bool:
        """Update session information"""
        pass
    
    @abstractmethod
    def delete_session(self, session_id: str) -> bool:
        """Delete a session"""
        pass
    
    @abstractmethod
    def list_sessions(self) -> Dict[str, Dict[str, Any]]:
        """List all active sessions"""
        pass


class IContainerMonitor(ABC):
    """Interface for container monitoring"""
    
    @abstractmethod
    def get_container_logs(self, container_id: str, lines: int = 100) -> str:
        """Get container logs"""
        pass
    
    @abstractmethod
    def get_container_stats(self, container_id: str) -> Dict[str, Any]:
        """Get container resource usage statistics"""
        pass
    
    @abstractmethod
    def health_check(self, container_id: str) -> Dict[str, Any]:
        """Perform health check on container"""
        pass
