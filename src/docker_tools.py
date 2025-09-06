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
    
    def get_container_by_id(self, container_id: str) -> Optional[docker.models.containers.Container]:
        """Get container by ID if it exists and is running"""
        try:
            container = docker_client.containers.get(container_id)
            return container
        except docker.errors.NotFound:
            print(f"Container {container_id} not found")
            return None
        except Exception as e:
            print(f"Error getting container {container_id}: {e}")
            return None
    
    def is_container_running(self, container_id: str) -> bool:
        """Check if a container is currently running"""
        container = self.get_container_by_id(container_id)
        if container:
            container.reload()  # Refresh container state
            return container.status == 'running'
        return False
    
    def start_existing_container(self, container_id: str) -> Tuple[bool, str]:
        """Start an existing container and return success status and URL"""
        try:
            container = self.get_container_by_id(container_id)
            if not container:
                return False, "Container not found"
            
            # Check if already running
            container.reload()
            if container.status == 'running':
                # Get the existing port mapping
                ports = container.attrs['NetworkSettings']['Ports']
                if '3000/tcp' in ports and ports['3000/tcp']:
                    host_port = ports['3000/tcp'][0]['HostPort']
                    url = f"http://localhost:{host_port}"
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
                # Get port mapping
                ports = container.attrs['NetworkSettings']['Ports']
                if '3000/tcp' in ports and ports['3000/tcp']:
                    host_port = ports['3000/tcp'][0]['HostPort']
                    url = f"http://localhost:{host_port}"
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
            if container and container.status == 'running':
                container.stop()
                print(f"🛑 Stopped container {container_id}")
                return True
            return False
        except Exception as e:
            print(f"❌ Error stopping container {container_id}: {e}")
            return False
        
    def create_app_environment(self) -> dict:
        """Create a new React app environment in a Docker container"""
        print("Creating Docker-based app environment...")
        
        # Generate unique container name
        sandbox_id = str(uuid.uuid4())
        container_name = f"adp-sandbox-{sandbox_id}"
        
        try:
            # Build the sandbox image if it doesn't exist
            try:
                docker_client.images.get("adp-sandbox:latest")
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
                    tag="adp-sandbox:latest",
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
                "adp-sandbox:latest",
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
        
        # Get all project files from /app directory (excluding node_modules)
        try:
            # Load from entire project root to get all files
            tar_stream, _ = container.get_archive("/app")
            
            # Extract tar archive
            tar_data = b''.join(tar_stream)
            tar_file = tarfile.open(fileobj=io.BytesIO(tar_data))
            
            for member in tar_file.getmembers():
                if member.isfile():
                    # Skip node_modules, .git, and other unwanted directories
                    if any(excluded in member.path for excluded in ['node_modules', '.git', 'dist', 'build', '.next']):
                        continue
                    
                    # Remove /app prefix to get relative path for frontend
                    # member.path looks like "app/src/index.js", we want "src/index.js"
                    relative_path = member.path
                    if relative_path.startswith('app/'):
                        relative_path = relative_path[4:]  # Remove "app/" prefix
                    
                    # Skip if path is empty after removing prefix
                    if not relative_path:
                        continue
                    
                    # Extract file content
                    file_obj = tar_file.extractfile(member)
                    if file_obj:
                        try:
                            file_map[relative_path] = file_obj.read().decode('utf-8', errors='ignore')
                            print(f"📄 Loaded file: {relative_path} ({len(file_map[relative_path])} chars)")
                        except Exception as e:
                            print(f"Error reading file {relative_path}: {e}")
                            continue
            
            tar_file.close()
            
        except Exception as e:
            print(f"Error loading project files: {e}")
        
        # Get package.json specifically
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
        
        print(f"Loaded {len(file_map)} files from sandbox {sandbox_id}")
        return file_map, package_json
    
    def edit_code(self, sandbox_id: str, code_map: Dict[str, str]) -> dict:
        """Edit code in the sandbox container with enhanced debugging"""
        print(f"🔧 DockerSandboxManager.edit_code called for sandbox {sandbox_id}")
        print(f"📁 Files to write: {len(code_map)}")
        
        container = self.containers.get(sandbox_id)
        if not container:
            error_msg = f"Sandbox {sandbox_id} not found in active containers"
            print(f"❌ {error_msg}")
            print(f"📋 Available sandboxes: {list(self.containers.keys())}")
            raise ValueError(error_msg)
        
        # Check container status
        try:
            container.reload()
            if container.status != 'running':
                error_msg = f"Container {sandbox_id} is not running (status: {container.status})"
                print(f"❌ {error_msg}")
                raise ValueError(error_msg)
        except Exception as e:
            error_msg = f"Failed to check container status: {e}"
            print(f"❌ {error_msg}")
            raise ValueError(error_msg)
        
        successful_files = []
        failed_files = []
        
        for sandbox_path, content in code_map.items():
            try:
                print(f"📝 Processing file: {sandbox_path} ({len(content)} chars)")
                
                # Validate path
                if not sandbox_path or not sandbox_path.strip():
                    print(f"⚠️ Skipping empty path")
                    failed_files.append({"path": sandbox_path, "error": "Empty path"})
                    continue
                
                # Validate content
                if content is None:
                    print(f"⚠️ Skipping null content for {sandbox_path}")
                    failed_files.append({"path": sandbox_path, "error": "Null content"})
                    continue
                
                # Create a tar archive with the file content
                tar_stream = io.BytesIO()
                tar = tarfile.open(fileobj=tar_stream, mode='w')
                
                # Get filename from path
                filename = Path(sandbox_path).name
                if not filename:
                    print(f"⚠️ Could not extract filename from path: {sandbox_path}")
                    failed_files.append({"path": sandbox_path, "error": "Invalid filename"})
                    continue
                
                # Ensure content is string
                content_str = str(content) if content is not None else ""
                
                # Add file to tar
                file_data = content_str.encode('utf-8')
                tarinfo = tarfile.TarInfo(name=filename)
                tarinfo.size = len(file_data)
                tarinfo.mode = 0o644  # Standard file permissions
                tar.addfile(tarinfo, io.BytesIO(file_data))
                tar.close()
                
                # Get parent directory and ensure it's absolute within the container
                parent_dir = str(Path(sandbox_path).parent)
                
                # Convert relative paths to absolute container paths
                if parent_dir == '.' or parent_dir == '':
                    # File is in root, default to /app/src
                    parent_dir = '/app/src'
                elif not parent_dir.startswith('/'):
                    # Relative path, prepend /app/
                    parent_dir = f'/app/{parent_dir}'
                elif parent_dir.startswith('/') and not parent_dir.startswith('/app/'):
                    # Absolute path but not in /app/, prepend /app
                    parent_dir = f'/app{parent_dir}'
                
                print(f"🔍 Original sandbox_path: {sandbox_path}")
                print(f"📂 Resolved parent directory: {parent_dir}")
                print(f"📄 Target filename: {filename}")
                
                # Construct full target path for verification
                full_target_path = f"{parent_dir}/{filename}"
                print(f"🎯 Full target path: {full_target_path}")                # Ensure parent directory exists
                mkdir_result = container.exec_run(f"mkdir -p {parent_dir}")
                if mkdir_result.exit_code != 0:
                    error_msg = f"Failed to create directory {parent_dir}: {mkdir_result.output.decode()}"
                    print(f"❌ {error_msg}")
                    failed_files.append({"path": sandbox_path, "error": error_msg})
                    continue
                
                # Upload file
                tar_stream.seek(0)
                success = container.put_archive(parent_dir, tar_stream.getvalue())
                
                if success:
                    print(f"✅ Successfully wrote file: {sandbox_path}")
                    successful_files.append(sandbox_path)
                    
                    # Verify file was written using the full container path
                    verify_result = container.exec_run(f"ls -la {full_target_path}")
                    if verify_result.exit_code == 0:
                        print(f"✅ File verified: {verify_result.output.decode().strip()}")
                        
                        # Also verify content
                        cat_result = container.exec_run(f"head -c 100 {full_target_path}")
                        if cat_result.exit_code == 0:
                            print(f"📝 Content preview: {cat_result.output.decode()[:100]}...")
                    else:
                        print(f"⚠️ File verification failed: {verify_result.output.decode()}")
                        
                        # Try to list the parent directory to see what's there
                        ls_result = container.exec_run(f"ls -la {parent_dir}")
                        if ls_result.exit_code == 0:
                            print(f"📋 Parent directory contents: {ls_result.output.decode()}")
                        else:
                            print(f"❌ Cannot list parent directory: {ls_result.output.decode()}")
                else:
                    error_msg = f"put_archive returned False for {sandbox_path}"
                    print(f"❌ {error_msg}")
                    failed_files.append({"path": sandbox_path, "error": error_msg})
                
            except Exception as e:
                error_msg = f"Error writing file {sandbox_path}: {str(e)}"
                print(f"❌ {error_msg}")
                import traceback
                traceback.print_exc()
                failed_files.append({"path": sandbox_path, "error": error_msg})
        
        result = {
            "sandbox_id": sandbox_id,
            "successful_files": successful_files,
            "failed_files": failed_files,
            "total_files": len(code_map),
            "success_count": len(successful_files),
            "failure_count": len(failed_files)
        }
        
        print(f"📊 Edit summary: {len(successful_files)} success, {len(failed_files)} failed out of {len(code_map)} total")
        
        if failed_files:
            print("❌ Failed files:")
            for failed in failed_files:
                print(f"   - {failed['path']}: {failed['error']}")
        
        return result
    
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

    def create_project_zip(self, sandbox_id: str) -> bytes:
        """Create a ZIP file of the project from the Docker container"""
        print(f"Creating ZIP file for sandbox {sandbox_id}")
        
        container = self.containers.get(sandbox_id)
        if not container:
            raise ValueError(f"Sandbox {sandbox_id} not found")
        
        import zipfile
        import io
        
        # Create ZIP file in memory
        zip_buffer = io.BytesIO()
        
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            try:
                # Get all project files from /app directory
                tar_stream, _ = container.get_archive("/app")
                
                # Extract tar archive
                tar_data = b''.join(tar_stream)
                tar_file = tarfile.open(fileobj=io.BytesIO(tar_data))
                
                exclude_patterns = [
                    'node_modules', '.git', 'dist', 'build', '.next', 
                    '.DS_Store', '.log', 'package-lock.json', 'yarn.lock'
                ]
                
                for member in tar_file.getmembers():
                    if member.isfile():
                        # Skip excluded files/directories
                        if any(excluded in member.path for excluded in exclude_patterns):
                            continue
                        
                        # Remove 'app/' prefix from path for cleaner ZIP structure
                        clean_path = member.path
                        if clean_path.startswith('app/'):
                            clean_path = clean_path[4:]
                        
                        # Skip if path is empty after removing prefix
                        if not clean_path:
                            continue
                        
                        # Extract file content and add to ZIP
                        file_obj = tar_file.extractfile(member)
                        if file_obj:
                            try:
                                file_content = file_obj.read()
                                zip_file.writestr(clean_path, file_content)
                                print(f"📄 Added to ZIP: {clean_path}")
                            except Exception as e:
                                print(f"Error adding file {clean_path} to ZIP: {e}")
                
                tar_file.close()
                
            except Exception as e:
                print(f"Error creating ZIP file: {e}")
                raise
        
        zip_buffer.seek(0)
        zip_data = zip_buffer.getvalue()
        print(f"✅ Created ZIP file with {len(zip_data)} bytes")
        
        return zip_data

# Global sandbox manager instance
sandbox_manager = DockerSandboxManager()

# Wrapper functions to maintain compatibility with existing code
def create_app_environment() -> dict:
    return sandbox_manager.create_app_environment()

def load_code(sandbox_id: str) -> Tuple[Dict[str, str], str]:
    return sandbox_manager.load_code(sandbox_id)

def edit_code(sandbox_id: str, code_map: Dict[str, str]) -> dict:
    return sandbox_manager.edit_code(sandbox_id, code_map)

def create_project_zip(sandbox_id: str) -> bytes:
    return sandbox_manager.create_project_zip(sandbox_id)
