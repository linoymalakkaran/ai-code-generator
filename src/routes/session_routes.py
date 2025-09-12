"""
FastAPI routes for session management.
"""
import sys
import os
from datetime import datetime
from fastapi import APIRouter, Response, Depends

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from services.agent_service import AgentService
from docker_tools import DockerSandboxManager
from dependencies.auth import get_current_user

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@router.get("")
async def list_sessions(
    current_user=Depends(get_current_user)
):
    """Get list of all sessions for the authenticated user."""
    agent = AgentService()
    sessions = agent.session_manager.list_sessions(user_id=current_user.id)
    return {"sessions": sessions}


@router.get("/{session_id}")
async def get_session(
    session_id: str,
    current_user=Depends(get_current_user)
):
    """Get specific session information for the authenticated user."""
    agent = AgentService()
    session_data = agent.session_manager.load_session(session_id, user_id=current_user.id)
    
    if not session_data:
        return {"error": "Session not found"}, 404
    
    return {"session": session_data}


@router.get("/{session_id}/history")
async def get_session_history(
    session_id: str,
    current_user=Depends(get_current_user)
):
    """Get chat history for a session."""
    agent = AgentService()
    
    if not agent.session_manager.session_exists(session_id):
        return {"error": "Session not found"}, 404
    
    history = agent.session_manager.get_chat_history(session_id)
    return {"history": history, "session_id": session_id}


@router.get("/{session_id}/container")
async def get_session_container(
    session_id: str,
    current_user=Depends(get_current_user)
):
    """Get container information for a session."""
    agent = AgentService()
    container_data = agent.session_manager.get_container_data(session_id)
    
    if not container_data:
        return {"error": "Session or container not found"}, 404
    
    # Check if container is still running
    sandbox_manager = DockerSandboxManager()
    container_id = container_data.get("sandbox_id")
    
    if container_id:
        is_running = sandbox_manager.is_container_running(container_id)
        container_data["is_running"] = is_running
    
    return {"container": container_data, "session_id": session_id}


@router.get("/{session_id}/download")
async def download_project(
    session_id: str,
    current_user=Depends(get_current_user)
):
    """Download project as ZIP file directly from Docker container."""
    print(f"📥 Download request for session: {session_id}")
    
    try:
        agent = AgentService()
        
        # Check if session exists
        if not agent.session_manager.session_exists(session_id):
            return Response(content="Session not found", status_code=404)
        
        # Get session data and create ZIP
        session_data = agent.session_manager.load_session(session_id)
        if not session_data or "container_data" not in session_data:
            return Response(content="Session container not found", status_code=404)
            
        sandbox_id = session_data["container_data"]["sandbox_id"]
        print(f"📦 Creating ZIP for sandbox: {sandbox_id}")
        
        # Import the tools facade to create ZIP directly from sandbox_id
        from tools import create_project_zip
        
        # Create ZIP file directly from Docker container using sandbox_id
        zip_data = create_project_zip(sandbox_id)
        
        # Generate filename with session ID and date
        filename = f"project-{session_id}-{datetime.now().strftime('%Y-%m-%d')}.zip"
        
        print(f"✅ Serving ZIP file: {filename} ({len(zip_data)} bytes)")
        
        # Return ZIP file as response
        return Response(
            content=zip_data,
            media_type="application/zip",
            headers={
                "Content-Disposition": f"attachment; filename={filename}",
                "Content-Length": str(len(zip_data))
            }
        )
        
    except Exception as e:
        print(f"❌ Error creating ZIP for session {session_id}: {e}")
        import traceback
        traceback.print_exc()
        return Response(content=f"Error creating ZIP file: {str(e)}", status_code=500)
