import docker
import tempfile
import json
import uuid
import time
from pathlib import Path
from typing import Dict, Tuple, Optional
import tarfile
import io

# Initialize Docker client
try:
    docker_client = docker.from_env()
except Exception as e:
    print(f"Warning: Could not initialize Docker client: {e}")
    docker_client = None

# Default paths
DEFAULT_CODE_PATH = "/app/src"
DEFAULT_PROJECT_ROOT = "/app"

class DockerSandboxManager:
    def __init__(self):
        self.containers: Dict[str, docker.models.containers.Container] = {}
        self.container_urls: Dict[str, str] = {}
        
        # Initialize Docker client
        if docker_client is None:
            raise RuntimeError("Docker client could not be initialized. Please check Docker installation.")
        
    def create_app_environment(self) -> dict:
        """Create a new React app environment in a Docker container"""
        print("Creating Docker-based app environment...")
        
        # Generate unique container name
        sandbox_id = str(uuid.uuid4())
        container_name = f"lovable-sandbox-{sandbox_id}"
        
        try:
            # Build the sandbox image if it doesn't exist
            try:
                docker_client.images.get("lovable-sandbox:latest")
                print("Using existing sandbox image...")
            except docker.errors.ImageNotFound:
                print("Building sandbox image from Dockerfile...")
                # Build directly from Dockerfile content instead of path
                dockerfile_content = '''
FROM node:20-alpine

# Install git and other necessary tools
RUN apk add --no-cache git curl

# Set working directory
WORKDIR /app

# Clone the React template and install dependencies
RUN git clone https://github.com/beam-cloud/react-vite-shadcn-ui.git . && \\
    rm -f pnpm-lock.yaml && \\
    npm install && \\
    npm install @tanstack/react-query react-router-dom recharts sonner zod react-hook-form @hookform/resolvers date-fns uuid

# Expose port 3000
EXPOSE 3000

# Start the development server
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "3000"]
'''
                
                # Build image from string
                import io
                dockerfile_obj = io.BytesIO(dockerfile_content.encode('utf-8'))
                docker_client.images.build(
                    fileobj=dockerfile_obj,
                    tag="lovable-sandbox:latest",
                    rm=True
                )
                print("✅ Sandbox image built successfully")
            
            # Find an available port
            import socket
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(('', 0))
                port = s.getsockname()[1]
            
            # Create and start container
            container = docker_client.containers.run(
                "lovable-sandbox:latest",
                name=container_name,
                ports={'3000/tcp': port},
                detach=True,
                remove=True  # Auto-remove when stopped
            )
            
            # Wait for container to be ready
            time.sleep(5)
            
            url = f"http://localhost:{port}"
            
            self.containers[sandbox_id] = container
            self.container_urls[sandbox_id] = url
            
            print(f"React app created and started successfully! Access it at: {url}")
            
            return {
                "url": url,
                "sandbox_id": sandbox_id,
                "port": port
            }
            
        except Exception as e:
            print(f"Error creating app environment: {e}")
            raise
    
    def load_code(self, sandbox_id: str) -> Tuple[Dict[str, str], str]:
        """Load code from the sandbox container"""
        print(f"Loading code for sandbox {sandbox_id}")
        
        container = self.containers.get(sandbox_id)
        if not container:
            raise ValueError(f"Sandbox {sandbox_id} not found")
        
        file_map = {}
        
        # Get source files
        try:
            # Create tar archive of source directory
            tar_stream, _ = container.get_archive(DEFAULT_CODE_PATH)
            
            # Extract tar archive
            tar_data = b''.join(tar_stream)
            tar_file = tarfile.open(fileobj=io.BytesIO(tar_data))
            
            for member in tar_file.getmembers():
                if member.isfile():
                    # Get relative path from /app/src
                    rel_path = member.path
                    if rel_path.startswith('src/'):
                        rel_path = rel_path[4:]  # Remove 'src/' prefix
                    
                    full_path = f"{DEFAULT_CODE_PATH}/{rel_path}"
                    
                    # Extract file content
                    file_obj = tar_file.extractfile(member)
                    if file_obj:
                        file_map[full_path] = file_obj.read().decode('utf-8', errors='ignore')
            
            tar_file.close()
            
        except Exception as e:
            print(f"Error loading source files: {e}")
        
        # Get package.json
        package_json = "{}"
        try:
            tar_stream, _ = container.get_archive(f"{DEFAULT_PROJECT_ROOT}/package.json")
            tar_data = b''.join(tar_stream)
            tar_file = tarfile.open(fileobj=io.BytesIO(tar_data))
            
            for member in tar_file.getmembers():
                if member.name == "package.json":
                    file_obj = tar_file.extractfile(member)
                    if file_obj:
                        package_json = file_obj.read().decode('utf-8')
                    break
            
            tar_file.close()
            
        except Exception as e:
            print(f"Error loading package.json: {e}")
        
        return file_map, package_json
    
    def edit_code(self, sandbox_id: str, code_map: Dict[str, str]) -> dict:
        """Edit code in the sandbox container"""
        print(f"Editing code for sandbox {sandbox_id}")
        
        container = self.containers.get(sandbox_id)
        if not container:
            raise ValueError(f"Sandbox {sandbox_id} not found")
        
        for sandbox_path, content in code_map.items():
            try:
                # Create a tar archive with the file content
                tar_stream = io.BytesIO()
                tar = tarfile.open(fileobj=tar_stream, mode='w')
                
                # Get filename from path
                filename = Path(sandbox_path).name
                
                # Add file to tar
                file_data = content.encode('utf-8')
                tarinfo = tarfile.TarInfo(name=filename)
                tarinfo.size = len(file_data)
                tar.addfile(tarinfo, io.BytesIO(file_data))
                tar.close()
                
                # Get parent directory
                parent_dir = str(Path(sandbox_path).parent)
                
                # Ensure parent directory exists
                container.exec_run(f"mkdir -p {parent_dir}")
                
                # Upload file
                tar_stream.seek(0)
                container.put_archive(parent_dir, tar_stream.getvalue())
                
            except Exception as e:
                print(f"Error editing file {sandbox_path}: {e}")
        
        return {"sandbox_id": sandbox_id}
    
    def cleanup_sandbox(self, sandbox_id: str):
        """Clean up sandbox container"""
        container = self.containers.get(sandbox_id)
        if container:
            try:
                container.stop()
                container.remove()
            except:
                pass
            finally:
                del self.containers[sandbox_id]
                if sandbox_id in self.container_urls:
                    del self.container_urls[sandbox_id]

# Global sandbox manager instance
sandbox_manager = DockerSandboxManager()

# Wrapper functions to maintain compatibility with existing code
def create_app_environment() -> dict:
    return sandbox_manager.create_app_environment()

def load_code(sandbox_id: str) -> Tuple[Dict[str, str], str]:
    return sandbox_manager.load_code(sandbox_id)

def edit_code(sandbox_id: str, code_map: Dict[str, str]) -> dict:
    return sandbox_manager.edit_code(sandbox_id, code_map)
