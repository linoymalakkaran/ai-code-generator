"""
Port Management Service
Handles port allocation and management for containers
"""

import socket
import logging
from typing import Dict, Set
from ..interfaces.container_interfaces import IPortManager

logger = logging.getLogger(__name__)


class PortManagerService(IPortManager):
    """Service for managing port allocation and reservation"""
    
    def __init__(self):
        self.reserved_ports: Dict[int, str] = {}  # port -> session_id
        self.used_ports: Set[int] = set()
    
    def get_available_port(self, start_port: int = 3001, end_port: int = 4000) -> int:
        """Get an available port within the specified range"""
        for port in range(start_port, end_port + 1):
            if self.is_port_available(port) and port not in self.reserved_ports:
                return port
        
        raise RuntimeError(f"No available ports found in range {start_port}-{end_port}")
    
    def is_port_available(self, port: int) -> bool:
        """Check if a port is available for use"""
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(('localhost', port))
                return True
        except OSError:
            return False
    
    def reserve_port(self, port: int, session_id: str) -> bool:
        """Reserve a port for a specific session"""
        if port in self.reserved_ports:
            if self.reserved_ports[port] == session_id:
                logger.info(f"📌 Port {port} already reserved for session {session_id}")
                return True
            else:
                logger.warning(f"⚠️ Port {port} already reserved for different session")
                return False
        
        if not self.is_port_available(port):
            logger.warning(f"⚠️ Port {port} is not available")
            return False
        
        self.reserved_ports[port] = session_id
        self.used_ports.add(port)
        logger.info(f"📌 Reserved port {port} for session {session_id}")
        return True
    
    def release_port(self, port: int) -> bool:
        """Release a reserved port"""
        if port in self.reserved_ports:
            session_id = self.reserved_ports[port]
            del self.reserved_ports[port]
            self.used_ports.discard(port)
            logger.info(f"🔓 Released port {port} from session {session_id}")
            return True
        else:
            logger.warning(f"⚠️ Port {port} was not reserved")
            return False
    
    def get_port_for_session(self, session_id: str) -> int:
        """Get the reserved port for a session"""
        for port, sid in self.reserved_ports.items():
            if sid == session_id:
                return port
        raise ValueError(f"No port reserved for session {session_id}")
    
    def release_session_ports(self, session_id: str) -> int:
        """Release all ports reserved for a session"""
        released_count = 0
        ports_to_release = [port for port, sid in self.reserved_ports.items() if sid == session_id]
        
        for port in ports_to_release:
            if self.release_port(port):
                released_count += 1
        
        logger.info(f"🔓 Released {released_count} ports for session {session_id}")
        return released_count
    
    def get_port_status(self) -> Dict[str, any]:
        """Get current port allocation status"""
        return {
            "total_reserved": len(self.reserved_ports),
            "reserved_ports": dict(self.reserved_ports),
            "used_ports": list(self.used_ports),
            "available_range": "3001-4000"
        }
