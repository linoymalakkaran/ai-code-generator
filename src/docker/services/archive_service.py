"""
Archive Management Service
Handles TAR and ZIP file operations for project export
"""

import tarfile
import zipfile
import io
from typing import Dict
from ..interfaces.docker_interfaces import IArchiveManager
from .environment_service import EnvironmentManagerService


class ArchiveManagerService(IArchiveManager):
    """Service for handling archive operations"""
    
    def __init__(self, environment_service: EnvironmentManagerService):
        self.environment_service = environment_service
    
    def extract_tar_archive(self, tar_data: bytes, exclude_patterns: list) -> Dict[str, str]:
        """Extract files from TAR archive with exclusion patterns"""
        file_map = {}
        
        try:
            tar_file = tarfile.open(fileobj=io.BytesIO(tar_data))
            
            for member in tar_file.getmembers():
                if member.isfile():
                    # Skip excluded files/directories
                    if self._should_exclude_file(member.path, exclude_patterns):
                        continue
                    
                    # Remove 'app/' prefix from path for cleaner structure
                    clean_path = self._clean_path(member.path)
                    if not clean_path:
                        continue
                    
                    # Extract file content
                    file_obj = tar_file.extractfile(member)
                    if file_obj:
                        try:
                            file_map[clean_path] = file_obj.read().decode('utf-8', errors='ignore')
                        except Exception as e:
                            print(f"⚠️ Error reading file {clean_path}: {e}")
                            continue
            
            tar_file.close()
            
        except Exception as e:
            print(f"❌ Error extracting TAR archive: {e}")
            raise
        
        return file_map
    
    def create_zip_archive(self, file_map: Dict[str, str]) -> bytes:
        """Create ZIP archive from file map"""
        zip_buffer = io.BytesIO()
        
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            for file_path, content in file_map.items():
                try:
                    zip_file.writestr(file_path, content.encode('utf-8'))
                    print(f"📄 Added to ZIP: {file_path}")
                except Exception as e:
                    print(f"⚠️ Error adding file {file_path} to ZIP: {e}")
        
        zip_buffer.seek(0)
        return zip_buffer.getvalue()
    
    def create_project_zip(self, sandbox_id: str) -> bytes:
        """Create a ZIP file of the project from the Docker container"""
        print(f"📦 Creating ZIP file for sandbox {sandbox_id}")
        
        container = self.environment_service.get_container(sandbox_id)
        if not container:
            raise ValueError(f"Sandbox {sandbox_id} not found")
        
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
                        if self._should_exclude_file(member.path, exclude_patterns):
                            continue
                        
                        # Remove 'app/' prefix from path for cleaner ZIP structure
                        clean_path = self._clean_path(member.path)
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
                                print(f"⚠️ Error adding file {clean_path} to ZIP: {e}")
                
                tar_file.close()
                
            except Exception as e:
                print(f"❌ Error creating ZIP file: {e}")
                raise
        
        zip_buffer.seek(0)
        zip_data = zip_buffer.getvalue()
        print(f"✅ Created ZIP file with {len(zip_data)} bytes")
        
        return zip_data
    
    def _should_exclude_file(self, file_path: str, exclude_patterns: list) -> bool:
        """Check if file should be excluded based on patterns"""
        return any(excluded in file_path for excluded in exclude_patterns)
    
    def _clean_path(self, path: str) -> str:
        """Clean path by removing app/ prefix"""
        clean_path = path
        if clean_path.startswith('app/'):
            clean_path = clean_path[4:]
        return clean_path if clean_path else ""
