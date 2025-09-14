"""
Code Management Service
Handles loading and editing code within Docker containers
"""

import tarfile
import io
from pathlib import Path
from typing import Dict, Tuple, Any
from ..interfaces.docker_interfaces import ICodeManager
from ..utils.path_resolver import PathResolver
from .environment_service import EnvironmentManagerService


class CodeManagerService(ICodeManager):
    """Service for managing code operations within containers"""
    
    def __init__(self, environment_service: EnvironmentManagerService):
        self.environment_service = environment_service
        self.path_resolver = PathResolver()
    
    def load_code(self, sandbox_id: str) -> Tuple[Dict[str, str], str]:
        """Load code from the sandbox container"""
        print(f"📂 Loading code for sandbox {sandbox_id}")
        
        container = self.environment_service.get_container(sandbox_id)
        if not container:
            raise ValueError(f"Sandbox {sandbox_id} not found")
        
        file_map = {}
        package_json = "{}"
        
        # Load all project files
        file_map = self._load_project_files(container)
        
        # Load package.json specifically
        package_json = self._load_package_json(container)
        
        print(f"✅ Loaded {len(file_map)} files from sandbox {sandbox_id}")
        return file_map, package_json
    
    def edit_code(self, sandbox_id: str, code_map: Dict[str, str]) -> Dict[str, Any]:
        """Edit code in the sandbox container with enhanced debugging"""
        print(f"🔧 CodeManagerService.edit_code called for sandbox {sandbox_id}")
        print(f"📁 Files to write: {len(code_map)}")
        
        container = self.environment_service.get_container(sandbox_id)
        if not container:
            error_msg = f"Sandbox {sandbox_id} not found in active containers"
            print(f"❌ {error_msg}")
            raise ValueError(error_msg)
        
        # Validate container status
        self._validate_container_status(container, sandbox_id)
        
        successful_files = []
        failed_files = []
        
        for sandbox_path, content in code_map.items():
            try:
                result = self._write_file_to_container(
                    container, sandbox_path, content, sandbox_id
                )
                if result['success']:
                    successful_files.append(sandbox_path)
                else:
                    failed_files.append({
                        "path": sandbox_path, 
                        "error": result['error']
                    })
                    
            except Exception as e:
                error_msg = f"Error writing file {sandbox_path}: {str(e)}"
                print(f"❌ {error_msg}")
                failed_files.append({"path": sandbox_path, "error": error_msg})
        
        result = {
            "sandbox_id": sandbox_id,
            "successful_files": successful_files,
            "failed_files": failed_files,
            "total_files": len(code_map),
            "success_count": len(successful_files),
            "failure_count": len(failed_files)
        }
        
        self._log_edit_summary(result)
        return result
    
    def _load_project_files(self, container) -> Dict[str, str]:
        """Load all project files from container"""
        file_map = {}
        
        try:
            # Get all project files from /app directory (excluding node_modules)
            tar_stream, _ = container.get_archive("/app")
            
            # Extract tar archive
            tar_data = b''.join(tar_stream)
            tar_file = tarfile.open(fileobj=io.BytesIO(tar_data))
            
            exclude_patterns = ['node_modules', '.git', 'dist', 'build', '.next']
            
            for member in tar_file.getmembers():
                if member.isfile():
                    # Skip excluded directories
                    if any(excluded in member.path for excluded in exclude_patterns):
                        continue
                    
                    # Convert to relative path
                    relative_path = self._convert_to_relative_path(member.path)
                    if not relative_path:
                        print(f"⚠️ Skipping file with empty relative path: {member.path}")
                        continue
                    
                    # Extract file content
                    file_obj = tar_file.extractfile(member)
                    if file_obj:
                        try:
                            content = file_obj.read().decode('utf-8', errors='ignore')
                            file_map[relative_path] = content
                            print(f"📄 Loaded file: {relative_path} ({len(content)} chars)")
                        except Exception as e:
                            print(f"⚠️ Error reading file {relative_path}: {e}")
                            continue
            
            tar_file.close()
            
        except Exception as e:
            print(f"❌ Error loading project files: {e}")
        
        return file_map
    
    def _load_package_json(self, container) -> str:
        """Load package.json from container"""
        try:
            tar_stream, _ = container.get_archive("/app/package.json")
            tar_data = b''.join(tar_stream)
            tar_file = tarfile.open(fileobj=io.BytesIO(tar_data))
            
            for member in tar_file.getmembers():
                if member.name == "package.json":
                    file_obj = tar_file.extractfile(member)
                    if file_obj:
                        content = file_obj.read().decode('utf-8')
                        tar_file.close()
                        return content
                        
            tar_file.close()
            
        except Exception as e:
            print(f"⚠️ Error loading package.json: {e}")
        
        return "{}"
    
    def _convert_to_relative_path(self, full_path: str) -> str:
        """Convert container path to relative path"""
        # Remove /app prefix to get relative path for frontend
        relative_path = full_path
        
        # Handle different path formats from tar archive
        if relative_path.startswith('/app/'):
            relative_path = relative_path[5:]  # Remove "/app/" prefix
        elif relative_path.startswith('app/'):
            relative_path = relative_path[4:]  # Remove "app/" prefix
        elif relative_path.startswith('./app/'):
            relative_path = relative_path[6:]  # Remove "./app/" prefix
        
        # Ensure we don't return empty string for root files
        if not relative_path:
            return ""
        
        # Add leading slash to match the expected format from the AI
        if not relative_path.startswith('/'):
            relative_path = '/' + relative_path
        
        return relative_path
    
    def _validate_container_status(self, container, sandbox_id: str):
        """Validate that container is running"""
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
    
    def _write_file_to_container(self, container, sandbox_path: str, content: str, sandbox_id: str) -> Dict[str, Any]:
        """Write a single file to container"""
        print(f"📝 Processing file: {sandbox_path} ({len(content)} chars)")
        
        # Validate inputs
        if not sandbox_path or not sandbox_path.strip():
            return {"success": False, "error": "Empty path"}
        
        if content is None:
            return {"success": False, "error": "Null content"}
        
        try:
            # Create tar archive with file content
            tar_stream = io.BytesIO()
            tar = tarfile.open(fileobj=tar_stream, mode='w')
            
            # Get filename and parent directory
            filename = self.path_resolver.get_filename(sandbox_path)
            if not filename:
                return {"success": False, "error": "Invalid filename"}
            
            parent_dir = self.path_resolver.resolve_container_path(sandbox_path)
            
            print(f"🔍 Original sandbox_path: {sandbox_path}")
            print(f"📂 Resolved parent directory: {parent_dir}")
            print(f"📄 Target filename: {filename}")
            
            # Prepare file data
            content_str = str(content) if content is not None else ""
            file_data = content_str.encode('utf-8')
            
            # Add file to tar
            tarinfo = tarfile.TarInfo(name=filename)
            tarinfo.size = len(file_data)
            tarinfo.mode = 0o644
            tar.addfile(tarinfo, io.BytesIO(file_data))
            tar.close()
            
            # Ensure parent directory exists
            mkdir_result = container.exec_run(f"mkdir -p {parent_dir}")
            if mkdir_result.exit_code != 0:
                return {
                    "success": False, 
                    "error": f"Failed to create directory {parent_dir}: {mkdir_result.output.decode()}"
                }
            
            # Upload file
            tar_stream.seek(0)
            success = container.put_archive(parent_dir, tar_stream.getvalue())
            
            if success:
                print(f"✅ Successfully wrote file: {sandbox_path}")
                
                # Verify file was written
                full_target_path = f"{parent_dir}/{filename}"
                verify_result = container.exec_run(f"ls -la {full_target_path}")
                if verify_result.exit_code == 0:
                    print(f"✅ File verified: {verify_result.output.decode().strip()}")
                else:
                    print(f"⚠️ File verification failed: {verify_result.output.decode()}")
                
                return {"success": True, "error": None}
            else:
                return {"success": False, "error": "put_archive returned False"}
                
        except Exception as e:
            import traceback
            traceback.print_exc()
            return {"success": False, "error": str(e)}
    
    def _log_edit_summary(self, result: Dict[str, Any]):
        """Log summary of edit operation"""
        print(f"📊 Edit summary: {result['success_count']} success, {result['failure_count']} failed out of {result['total_files']} total")
        
        if result['failed_files']:
            print("❌ Failed files:")
            for failed in result['failed_files']:
                print(f"   - {failed['path']}: {failed['error']}")
