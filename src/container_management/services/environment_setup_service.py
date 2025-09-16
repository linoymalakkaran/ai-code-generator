"""
Environment Setup Service
Handles container environment configuration and setup
"""

import logging
import asyncio
from typing import Dict, Any
from ..interfaces.container_interfaces import IEnvironmentSetup
from .container_lifecycle_service import ContainerLifecycleService

logger = logging.getLogger(__name__)


class EnvironmentSetupService(IEnvironmentSetup):
    """Service for setting up container environments"""
    
    def __init__(self):
        self.container_service = ContainerLifecycleService()
    
    def setup_node_environment(self, container, work_dir: str = "/app") -> bool:
        """Setup Node.js environment in container"""
        try:
            # Check if Node.js is available
            result = self.container_service.execute_command(
                container.id, 
                "node --version",
                workdir=work_dir
            )
            
            if result['status'] == 'success' and result['exit_code'] == 0:
                node_version = result['output'].strip()
                logger.info(f"✅ Node.js detected: {node_version}")
                return True
            else:
                logger.error(f"❌ Node.js not available in container")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error setting up Node.js environment: {e}")
            return False
    
    def install_dependencies(self, container, work_dir: str = "/app") -> bool:
        """Install project dependencies"""
        try:
            # Check if package.json exists
            result = self.container_service.execute_command(
                container.id,
                "ls -la package.json",
                workdir=work_dir
            )
            
            if result['status'] != 'success' or result['exit_code'] != 0:
                logger.warning(f"⚠️ No package.json found in {work_dir}")
                return True  # Not an error if no package.json
            
            logger.info(f"📦 Installing dependencies in {work_dir}...")
            
            # Install dependencies
            install_result = self.container_service.execute_command(
                container.id,
                "npm install",
                workdir=work_dir
            )
            
            if install_result['status'] == 'success' and install_result['exit_code'] == 0:
                logger.info(f"✅ Dependencies installed successfully")
                return True
            else:
                logger.error(f"❌ Failed to install dependencies: {install_result.get('output', 'Unknown error')}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error installing dependencies: {e}")
            return False
    
    async def start_dev_server(self, container, work_dir: str = "/app") -> bool:
        """Start development server"""
        try:
            logger.info(f"🚀 Starting development server in {work_dir}...")
            
            # Start dev server in background
            result = self.container_service.execute_command(
                container.id,
                "nohup npm run dev > /dev/null 2>&1 &",
                workdir=work_dir
            )
            
            if result['status'] == 'success':
                # Wait a moment for server to start
                await asyncio.sleep(3)
                
                # Check if server is running by looking for process
                check_result = self.container_service.execute_command(
                    container.id,
                    "pgrep -f 'npm run dev'",
                    workdir=work_dir
                )
                
                if check_result['status'] == 'success' and check_result['exit_code'] == 0:
                    logger.info(f"✅ Development server started successfully")
                    return True
                else:
                    logger.warning(f"⚠️ Development server may not be running")
                    return False
            else:
                logger.error(f"❌ Failed to start development server: {result.get('output', 'Unknown error')}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error starting development server: {e}")
            return False
    
    async def restart_dev_server(self, container, work_dir: str = "/app") -> bool:
        """Restart development server"""
        try:
            logger.info(f"🔄 Restarting development server in {work_dir}...")
            
            # Kill existing dev server processes
            kill_result = self.container_service.execute_command(
                container.id,
                "pkill -f 'npm run dev' || true",  # Don't fail if no process found
                workdir=work_dir
            )
            
            # Wait for processes to terminate
            await asyncio.sleep(2)
            
            # Start dev server again
            return await self.start_dev_server(container, work_dir)
                
        except Exception as e:
            logger.error(f"❌ Error restarting development server: {e}")
            return False
    
    def setup_python_environment(self, container, work_dir: str = "/app") -> bool:
        """Setup Python environment in container"""
        try:
            # Check if Python is available
            result = self.container_service.execute_command(
                container.id,
                "python --version",
                workdir=work_dir
            )
            
            if result['status'] == 'success' and result['exit_code'] == 0:
                python_version = result['output'].strip()
                logger.info(f"✅ Python detected: {python_version}")
                return True
            else:
                # Try python3
                result = self.container_service.execute_command(
                    container.id,
                    "python3 --version",
                    workdir=work_dir
                )
                
                if result['status'] == 'success' and result['exit_code'] == 0:
                    python_version = result['output'].strip()
                    logger.info(f"✅ Python3 detected: {python_version}")
                    return True
                else:
                    logger.error(f"❌ Python not available in container")
                    return False
                    
        except Exception as e:
            logger.error(f"❌ Error setting up Python environment: {e}")
            return False
    
    def install_python_dependencies(self, container, work_dir: str = "/app") -> bool:
        """Install Python dependencies"""
        try:
            # Check if requirements.txt exists
            result = self.container_service.execute_command(
                container.id,
                "ls -la requirements.txt",
                workdir=work_dir
            )
            
            if result['status'] == 'success' and result['exit_code'] == 0:
                logger.info(f"📦 Installing Python dependencies from requirements.txt...")
                
                # Install dependencies
                install_result = self.container_service.execute_command(
                    container.id,
                    "pip install -r requirements.txt",
                    workdir=work_dir
                )
                
                if install_result['status'] == 'success' and install_result['exit_code'] == 0:
                    logger.info(f"✅ Python dependencies installed successfully")
                    return True
                else:
                    logger.error(f"❌ Failed to install Python dependencies: {install_result.get('output', 'Unknown error')}")
                    return False
            else:
                logger.info(f"📝 No requirements.txt found, skipping Python dependency installation")
                return True  # Not an error if no requirements.txt
                
        except Exception as e:
            logger.error(f"❌ Error installing Python dependencies: {e}")
            return False
    
    def get_environment_info(self, container, work_dir: str = "/app") -> Dict[str, Any]:
        """Get environment information"""
        try:
            info = {
                'container_id': container.id,
                'work_dir': work_dir,
                'node_available': False,
                'python_available': False,
                'npm_available': False,
                'pip_available': False,
                'processes': []
            }
            
            # Check Node.js
            node_result = self.container_service.execute_command(
                container.id, "node --version", workdir=work_dir
            )
            if node_result['status'] == 'success' and node_result['exit_code'] == 0:
                info['node_available'] = True
                info['node_version'] = node_result['output'].strip()
            
            # Check NPM
            npm_result = self.container_service.execute_command(
                container.id, "npm --version", workdir=work_dir
            )
            if npm_result['status'] == 'success' and npm_result['exit_code'] == 0:
                info['npm_available'] = True
                info['npm_version'] = npm_result['output'].strip()
            
            # Check Python
            python_result = self.container_service.execute_command(
                container.id, "python3 --version", workdir=work_dir
            )
            if python_result['status'] == 'success' and python_result['exit_code'] == 0:
                info['python_available'] = True
                info['python_version'] = python_result['output'].strip()
            
            # Check pip
            pip_result = self.container_service.execute_command(
                container.id, "pip --version", workdir=work_dir
            )
            if pip_result['status'] == 'success' and pip_result['exit_code'] == 0:
                info['pip_available'] = True
                info['pip_version'] = pip_result['output'].strip()
            
            # Get running processes
            ps_result = self.container_service.execute_command(
                container.id, "ps aux", workdir=work_dir
            )
            if ps_result['status'] == 'success' and ps_result['exit_code'] == 0:
                info['processes'] = ps_result['output'].strip().split('\n')
            
            return info
            
        except Exception as e:
            logger.error(f"❌ Error getting environment info: {e}")
            return {'error': str(e)}
