import docker
import os
import json
import logging
import tempfile
import shutil
from pathlib import Path
from typing import Dict, Optional, Any
import uuid

logger = logging.getLogger(__name__)

class ContainerManager:
    def __init__(self):
        self.docker_client = docker.from_env()
        self.active_containers: Dict[str, Dict[str, Any]] = {}
        self.base_image = "node:18-alpine"
        
    def create_session_container(self, session_id: str) -> Dict[str, Any]:
        """
        Create a new Docker container for a user session.
        """
        try:
            # Create a temporary directory for this session
            session_dir = Path(f"./sessions/{session_id}")
            session_dir.mkdir(parents=True, exist_ok=True)
            
            # Create the basic React/Vite project structure
            self._create_base_project(session_dir)
            
            # Generate a unique port for this container
            port = self._get_available_port()
            
            # Create and start the container
            container = self.docker_client.containers.run(
                self.base_image,
                command="tail -f /dev/null",  # Keep container running
                detach=True,
                name=f"session-{session_id}",
                ports={'5173/tcp': port},
                volumes={
                    str(session_dir.absolute()): {'bind': '/app', 'mode': 'rw'}
                },
                working_dir='/app',
                environment={
                    'NODE_ENV': 'development'
                }
            )
            
            # Setup the development environment inside the container
            self._setup_container_environment(container)
            
            container_info = {
                'container_id': container.id,
                'container_name': container.name,
                'port': port,
                'session_dir': str(session_dir),
                'url': f'http://localhost:{port}',
                'status': 'running'
            }
            
            self.active_containers[session_id] = container_info
            
            logger.info(f"Created container for session {session_id} on port {port}")
            return container_info
            
        except Exception as e:
            logger.error(f"Error creating container for session {session_id}: {e}")
            return {
                'status': 'error',
                'message': str(e)
            }
    
    def _create_base_project(self, session_dir: Path):
        """
        Create the base React/Vite project structure.
        """
        # Create directory structure
        (session_dir / "src").mkdir(exist_ok=True)
        (session_dir / "src" / "components").mkdir(exist_ok=True)
        (session_dir / "src" / "components" / "ui").mkdir(exist_ok=True)
        (session_dir / "src" / "lib").mkdir(exist_ok=True)
        (session_dir / "public").mkdir(exist_ok=True)
        
        # Copy base files from the frontend template
        frontend_template = Path("./frontend")
        if frontend_template.exists():
            # Copy package.json
            if (frontend_template / "package.json").exists():
                shutil.copy2(frontend_template / "package.json", session_dir / "package.json")
            
            # Copy other essential files
            essential_files = [
                "vite.config.ts",
                "tsconfig.json", 
                "tsconfig.app.json",
                "tsconfig.node.json",
                "tailwind.config.js",
                "postcss.config.js",
                "components.json"
            ]
            
            for file in essential_files:
                src_file = frontend_template / file
                if src_file.exists():
                    shutil.copy2(src_file, session_dir / file)
        
        # Create basic index.html
        index_html = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <link rel="icon" type="image/svg+xml" href="/vite.svg" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>AI Generated App</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>"""
        
        with open(session_dir / "index.html", "w") as f:
            f.write(index_html)
        
        # Create basic main.tsx
        main_tsx = """import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App.tsx'
import './index.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)"""
        
        with open(session_dir / "src" / "main.tsx", "w") as f:
            f.write(main_tsx)
        
        # Create basic App.tsx
        app_tsx = """function App() {
  return (
    <div className="min-h-screen bg-gray-100 flex items-center justify-center">
      <div className="text-center">
        <h1 className="text-4xl font-bold text-gray-900 mb-4">
          Welcome to Your AI Generated App
        </h1>
        <p className="text-gray-600">
          Your app is being generated. Please wait...
        </p>
      </div>
    </div>
  )
}

export default App"""
        
        with open(session_dir / "src" / "App.tsx", "w") as f:
            f.write(app_tsx)
        
        # Create basic CSS
        index_css = """@tailwind base;
@tailwind components;
@tailwind utilities;

body {
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', 'Oxygen',
    'Ubuntu', 'Cantarell', 'Fira Sans', 'Droid Sans', 'Helvetica Neue',
    sans-serif;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}"""
        
        with open(session_dir / "src" / "index.css", "w") as f:
            f.write(index_css)
    
    def _setup_container_environment(self, container):
        """
        Setup the development environment inside the container.
        """
        try:
            # Install dependencies
            container.exec_run("npm install", workdir="/app")
            
            # Start the development server in the background
            container.exec_run("npm run dev &", workdir="/app", detach=True)
            
            logger.info(f"Setup complete for container {container.name}")
        except Exception as e:
            logger.error(f"Error setting up container environment: {e}")
    
    def _get_available_port(self) -> int:
        """
        Get an available port for the container.
        """
        import socket
        
        # Start from port 3001 and find the next available port
        port = 3001
        while port < 4000:
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.bind(('', port))
                    return port
            except OSError:
                port += 1
        
        raise Exception("No available ports found")
    
    def write_files_to_container(self, session_id: str, files: Dict[str, str]) -> Dict[str, Any]:
        """
        Write generated files to the session container.
        """
        try:
            if session_id not in self.active_containers:
                return {
                    'status': 'error',
                    'message': f'No active container for session {session_id}'
                }
            
            container_info = self.active_containers[session_id]
            session_dir = Path(container_info['session_dir'])
            
            results = []
            for file_path, content in files.items():
                try:
                    # Ensure the file path is within the session directory
                    if file_path.startswith('/'):
                        file_path = file_path[1:]
                    
                    full_path = session_dir / file_path
                    full_path.parent.mkdir(parents=True, exist_ok=True)
                    
                    with open(full_path, 'w', encoding='utf-8') as f:
                        f.write(content)
                    
                    results.append({
                        'file': file_path,
                        'status': 'success'
                    })
                    
                    logger.info(f"Wrote file {file_path} to session {session_id}")
                    
                except Exception as e:
                    results.append({
                        'file': file_path,
                        'status': 'error',
                        'message': str(e)
                    })
                    logger.error(f"Error writing file {file_path}: {e}")
            
            # Restart the dev server to pick up changes
            container = self.docker_client.containers.get(container_info['container_id'])
            container.exec_run("pkill -f 'npm run dev'", workdir="/app")
            container.exec_run("npm run dev &", workdir="/app", detach=True)
            
            return {
                'status': 'success',
                'results': results,
                'url': container_info['url']
            }
            
        except Exception as e:
            logger.error(f"Error writing files to container {session_id}: {e}")
            return {
                'status': 'error',
                'message': str(e)
            }
    
    def get_container_info(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        Get information about a session container.
        """
        return self.active_containers.get(session_id)
    
    def stop_container(self, session_id: str) -> Dict[str, Any]:
        """
        Stop and remove a session container.
        """
        try:
            if session_id not in self.active_containers:
                return {
                    'status': 'error',
                    'message': f'No active container for session {session_id}'
                }
            
            container_info = self.active_containers[session_id]
            container = self.docker_client.containers.get(container_info['container_id'])
            
            container.stop()
            container.remove()
            
            # Clean up session directory
            session_dir = Path(container_info['session_dir'])
            if session_dir.exists():
                shutil.rmtree(session_dir)
            
            del self.active_containers[session_id]
            
            logger.info(f"Stopped and removed container for session {session_id}")
            return {
                'status': 'success',
                'message': f'Container for session {session_id} stopped'
            }
            
        except Exception as e:
            logger.error(f"Error stopping container for session {session_id}: {e}")
            return {
                'status': 'error',
                'message': str(e)
            }
    
    def list_active_containers(self) -> Dict[str, Any]:
        """
        List all active session containers.
        """
        return {
            'active_sessions': len(self.active_containers),
            'containers': self.active_containers
        }
    
    def cleanup_all_containers(self):
        """
        Stop and remove all session containers.
        """
        for session_id in list(self.active_containers.keys()):
            self.stop_container(session_id)

# Global container manager instance
container_manager = ContainerManager()
