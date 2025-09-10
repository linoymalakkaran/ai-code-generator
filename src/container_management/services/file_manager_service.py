"""
File Manager Service
Handles file operations for container sessions
"""

import logging
import shutil
from pathlib import Path
from typing import Dict, List, Any
from ..interfaces.container_interfaces import IFileManager

logger = logging.getLogger(__name__)


class FileManagerService(IFileManager):
    """Service for managing file operations in sessions"""
    
    def __init__(self):
        self.sessions_base_dir = Path("./sessions")
        self.sessions_base_dir.mkdir(exist_ok=True)
    
    def write_files(self, session_id: str, files: Dict[str, str]) -> Dict[str, Any]:
        """Write files to session directory"""
        try:
            session_dir = self.sessions_base_dir / session_id
            if not session_dir.exists():
                return {
                    'status': 'error',
                    'message': f'Session directory for {session_id} does not exist'
                }
            
            results = []
            successful_files = []
            failed_files = []
            
            for file_path, content in files.items():
                try:
                    # Ensure the file path is within the session directory
                    if file_path.startswith('/'):
                        file_path = file_path[1:]
                    
                    # Resolve full path
                    full_path = session_dir / file_path
                    
                    # Security check: ensure path is within session directory
                    if not self._is_safe_path(full_path, session_dir):
                        failed_files.append({
                            'file': file_path,
                            'status': 'error',
                            'message': 'Invalid file path - outside session directory'
                        })
                        continue
                    
                    # Create parent directories if needed
                    full_path.parent.mkdir(parents=True, exist_ok=True)
                    
                    # Write file content
                    with open(full_path, 'w', encoding='utf-8') as f:
                        f.write(content)
                    
                    successful_files.append(file_path)
                    results.append({
                        'file': file_path,
                        'status': 'success',
                        'size': len(content.encode('utf-8'))
                    })
                    
                    logger.debug(f"📝 Wrote file {file_path} to session {session_id}")
                    
                except Exception as e:
                    failed_files.append({
                        'file': file_path,
                        'status': 'error',
                        'message': str(e)
                    })
                    logger.error(f"❌ Error writing file {file_path}: {e}")
            
            return {
                'status': 'success',
                'session_id': session_id,
                'total_files': len(files),
                'successful_files': len(successful_files),
                'failed_files': len(failed_files),
                'results': results,
                'successful_paths': successful_files,
                'failed_details': failed_files
            }
            
        except Exception as e:
            logger.error(f"❌ Error writing files to session {session_id}: {e}")
            return {
                'status': 'error',
                'message': str(e)
            }
    
    def read_files(self, session_id: str, file_paths: List[str]) -> Dict[str, str]:
        """Read files from session directory"""
        try:
            session_dir = self.sessions_base_dir / session_id
            if not session_dir.exists():
                logger.error(f"❌ Session directory for {session_id} does not exist")
                return {}
            
            file_contents = {}
            
            for file_path in file_paths:
                try:
                    # Clean file path
                    if file_path.startswith('/'):
                        file_path = file_path[1:]
                    
                    full_path = session_dir / file_path
                    
                    # Security check
                    if not self._is_safe_path(full_path, session_dir):
                        logger.warning(f"⚠️ Invalid file path attempted: {file_path}")
                        continue
                    
                    if full_path.exists() and full_path.is_file():
                        with open(full_path, 'r', encoding='utf-8') as f:
                            file_contents[file_path] = f.read()
                        logger.debug(f"📖 Read file {file_path} from session {session_id}")
                    else:
                        logger.warning(f"⚠️ File not found: {file_path}")
                        
                except Exception as e:
                    logger.error(f"❌ Error reading file {file_path}: {e}")
            
            return file_contents
            
        except Exception as e:
            logger.error(f"❌ Error reading files from session {session_id}: {e}")
            return {}
    
    def delete_files(self, session_id: str, file_paths: List[str]) -> Dict[str, Any]:
        """Delete files from session directory"""
        try:
            session_dir = self.sessions_base_dir / session_id
            if not session_dir.exists():
                return {
                    'status': 'error',
                    'message': f'Session directory for {session_id} does not exist'
                }
            
            results = []
            successful_deletions = []
            failed_deletions = []
            
            for file_path in file_paths:
                try:
                    # Clean file path
                    if file_path.startswith('/'):
                        file_path = file_path[1:]
                    
                    full_path = session_dir / file_path
                    
                    # Security check
                    if not self._is_safe_path(full_path, session_dir):
                        failed_deletions.append({
                            'file': file_path,
                            'status': 'error',
                            'message': 'Invalid file path - outside session directory'
                        })
                        continue
                    
                    if full_path.exists():
                        if full_path.is_file():
                            full_path.unlink()
                            successful_deletions.append(file_path)
                            results.append({
                                'file': file_path,
                                'status': 'success'
                            })
                            logger.debug(f"🗑️ Deleted file {file_path} from session {session_id}")
                        else:
                            failed_deletions.append({
                                'file': file_path,
                                'status': 'error',
                                'message': 'Path is not a file'
                            })
                    else:
                        failed_deletions.append({
                            'file': file_path,
                            'status': 'error',
                            'message': 'File does not exist'
                        })
                        
                except Exception as e:
                    failed_deletions.append({
                        'file': file_path,
                        'status': 'error',
                        'message': str(e)
                    })
                    logger.error(f"❌ Error deleting file {file_path}: {e}")
            
            return {
                'status': 'success',
                'session_id': session_id,
                'total_files': len(file_paths),
                'successful_deletions': len(successful_deletions),
                'failed_deletions': len(failed_deletions),
                'results': results,
                'successful_paths': successful_deletions,
                'failed_details': failed_deletions
            }
            
        except Exception as e:
            logger.error(f"❌ Error deleting files from session {session_id}: {e}")
            return {
                'status': 'error',
                'message': str(e)
            }
    
    def get_session_directory(self, session_id: str) -> Path:
        """Get the session directory path"""
        return self.sessions_base_dir / session_id
    
    def create_session_directory(self, session_id: str) -> bool:
        """Create session directory"""
        try:
            session_dir = self.get_session_directory(session_id)
            session_dir.mkdir(parents=True, exist_ok=True)
            logger.info(f"📁 Created session directory for {session_id}")
            return True
        except Exception as e:
            logger.error(f"❌ Error creating session directory for {session_id}: {e}")
            return False
    
    def delete_session_directory(self, session_id: str) -> bool:
        """Delete entire session directory"""
        try:
            session_dir = self.get_session_directory(session_id)
            if session_dir.exists():
                shutil.rmtree(session_dir)
                logger.info(f"🗑️ Deleted session directory for {session_id}")
            return True
        except Exception as e:
            logger.error(f"❌ Error deleting session directory for {session_id}: {e}")
            return False
    
    def list_session_files(self, session_id: str) -> List[str]:
        """List all files in session directory"""
        try:
            session_dir = self.get_session_directory(session_id)
            if not session_dir.exists():
                return []
            
            files = []
            for file_path in session_dir.rglob('*'):
                if file_path.is_file():
                    # Return relative path from session directory
                    relative_path = file_path.relative_to(session_dir)
                    files.append(str(relative_path))
            
            return files
            
        except Exception as e:
            logger.error(f"❌ Error listing files for session {session_id}: {e}")
            return []
    
    def get_file_stats(self, session_id: str) -> Dict[str, Any]:
        """Get statistics about session files"""
        try:
            session_dir = self.get_session_directory(session_id)
            if not session_dir.exists():
                return {
                    'exists': False,
                    'total_files': 0,
                    'total_size': 0
                }
            
            total_files = 0
            total_size = 0
            
            for file_path in session_dir.rglob('*'):
                if file_path.is_file():
                    total_files += 1
                    total_size += file_path.stat().st_size
            
            return {
                'exists': True,
                'session_id': session_id,
                'total_files': total_files,
                'total_size': total_size,
                'total_size_mb': round(total_size / (1024 * 1024), 2),
                'directory_path': str(session_dir)
            }
            
        except Exception as e:
            logger.error(f"❌ Error getting file stats for session {session_id}: {e}")
            return {
                'exists': False,
                'error': str(e)
            }
    
    def _is_safe_path(self, target_path: Path, base_path: Path) -> bool:
        """Check if target path is within base path (security check)"""
        try:
            target_path.resolve().relative_to(base_path.resolve())
            return True
        except ValueError:
            return False
