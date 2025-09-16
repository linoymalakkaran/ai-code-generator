"""
FastAPI routes for session management.
"""
import sys
import os
from datetime import datetime
from fastapi import APIRouter, Response, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from services.agent_service import AgentService
from docker_tools import DockerSandboxManager
from dependencies.auth import get_current_user
from factories.session_factory import SessionManagerFactory

router = APIRouter(prefix="/api/sessions", tags=["sessions"])
security = HTTPBearer()


def get_user_authenticated_agent(credentials: HTTPAuthorizationCredentials = Depends(security)) -> AgentService:
    """Create an AgentService with user-authenticated session manager."""
    jwt_token = credentials.credentials
    session_manager = SessionManagerFactory.create_session_manager(user_jwt_token=jwt_token)
    return AgentService(session_manager=session_manager)


@router.get("")
async def list_sessions(
    current_user=Depends(get_current_user),
    agent: AgentService = Depends(get_user_authenticated_agent)
):
    """Get list of all sessions for the authenticated user."""
    print(f"📋 API: Listing sessions for user {current_user.id}")
    sessions = agent.session_manager.list_sessions(user_id=current_user.id)
    print(f"📋 API: Found {len(sessions)} sessions")
    return {"sessions": sessions}


@router.get("/{session_id}/exists")
async def check_session_exists(
    session_id: str,
    current_user=Depends(get_current_user),
    agent: AgentService = Depends(get_user_authenticated_agent)
):
    """Check if a session exists and is accessible by the authenticated user."""
    print(f"🔍 Checking session existence: {session_id} for user: {current_user.id}")
    
    exists = agent.session_manager.session_exists(session_id, user_id=current_user.id)
    
    print(f"📋 Session exists result: {exists}")
    
    # Debug: Also try to load the session to see what happens
    if not exists:
        print(f"🔍 Session not found via exists(), trying load_session...")
        session_data = agent.session_manager.load_session(session_id, user_id=current_user.id)
        print(f"📋 Load session result: {session_data is not None}")
        if session_data:
            print(f"📋 Session data keys: {list(session_data.keys()) if session_data else 'None'}")
    
    return {"exists": exists, "session_id": session_id, "user_id": str(current_user.id)}


@router.get("/{session_id}")
async def get_session(
    session_id: str,
    current_user=Depends(get_current_user),
    agent: AgentService = Depends(get_user_authenticated_agent)
):
    """Get specific session information for the authenticated user."""
    # Check if session exists for this user
    if not agent.session_manager.session_exists(session_id, user_id=current_user.id):
        raise HTTPException(status_code=404, detail="Session not found or access denied")
    
    session_data = agent.session_manager.load_session(session_id, user_id=current_user.id)
    
    if not session_data:
        raise HTTPException(status_code=404, detail="Session not found")
    
    return {"session": session_data}


@router.get("/{session_id}/history")
async def get_session_history(
    session_id: str,
    current_user=Depends(get_current_user),
    agent: AgentService = Depends(get_user_authenticated_agent)
):
    """Get chat history for a session."""
    # Check if session exists for this user
    if not agent.session_manager.session_exists(session_id, user_id=current_user.id):
        raise HTTPException(status_code=404, detail="Session not found or access denied")
    
    history = await agent.session_manager.get_chat_history(session_id, user_id=current_user.id)
    return {"history": history, "session_id": session_id}


@router.get("/{session_id}/container")
async def get_session_container(
    session_id: str,
    current_user=Depends(get_current_user),
    agent: AgentService = Depends(get_user_authenticated_agent)
):
    """Get container information for a session."""
    # Check if session exists for this user
    if not agent.session_manager.session_exists(session_id, user_id=current_user.id):
        raise HTTPException(status_code=404, detail="Session not found or access denied")
    
    container_data = agent.session_manager.get_container_data(session_id, user_id=current_user.id)
    
    if not container_data:
        raise HTTPException(status_code=404, detail="Session or container not found")
    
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
    current_user=Depends(get_current_user),
    agent: AgentService = Depends(get_user_authenticated_agent)
):
    """Download project as ZIP file directly from Docker container."""
    print(f"📥 Download request for session: {session_id}")
    
    try:
        # Check if session exists for this user
        if not agent.session_manager.session_exists(session_id, user_id=current_user.id):
            raise HTTPException(status_code=404, detail="Session not found or access denied")
        
        # Get session data and create ZIP
        session_data = agent.session_manager.load_session(session_id, user_id=current_user.id)
        if not session_data or "latest_result" not in session_data:
            raise HTTPException(status_code=404, detail="Session container not found")
            
        sandbox_id = session_data["latest_result"]["sandbox_id"]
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


@router.post("/{session_id}/screenshot")
async def save_session_screenshot(
    session_id: str,
    screenshot_data: dict,
    current_user=Depends(get_current_user),
    agent: AgentService = Depends(get_user_authenticated_agent)
):
    """Save a screenshot to a session"""
    try:
        print(f"📸 Screenshot endpoint called for session {session_id}")
        print(f"📸 User ID: {current_user.id}")
        print(f"📸 Screenshot data keys: {list(screenshot_data.keys())}")
        
        preview_base64 = screenshot_data.get("preview_base64")
        
        if not preview_base64:
            print("❌ No screenshot data provided")
            return {"error": "No screenshot data provided"}, 400
        
        print(f"📸 Screenshot data length: {len(preview_base64)} characters")
        
        # Check if session exists first
        session_exists = agent.session_manager.session_exists(session_id, str(current_user.id))
        print(f"📸 Session exists: {session_exists}")
        
        if not session_exists:
            print(f"❌ Session {session_id} does not exist for user {current_user.id}")
            return {"error": f"Session {session_id} not found"}, 404
        
        # Update session with screenshot
        success = await agent.save_session_screenshot(session_id, preview_base64, str(current_user.id))
        
        if success:
            print(f"✅ Screenshot saved successfully for session {session_id}")
            return {"message": "Screenshot saved successfully", "session_id": session_id}
        else:
            print(f"❌ Failed to save screenshot for session {session_id}")
            return {"error": "Failed to save screenshot"}, 500
            
    except Exception as e:
        print(f"❌ Error saving screenshot for session {session_id}: {e}")
        import traceback
        traceback.print_exc()
        return {"error": f"Error saving screenshot: {str(e)}"}, 500


@router.delete("/{session_id}")
async def delete_session(
    session_id: str,
    current_user=Depends(get_current_user),
    agent: AgentService = Depends(get_user_authenticated_agent)
):
    """Delete a session and its associated container."""
    try:
        print(f"🗑️ Delete request for session: {session_id} by user: {current_user.id}")
        
        # Check if session exists for this user
        if not agent.session_manager.session_exists(session_id, user_id=current_user.id):
            print(f"❌ Session {session_id} not found for user {current_user.id}")
            raise HTTPException(status_code=404, detail="Session not found or access denied")
        
        # Get session data to find container info
        session_data = agent.session_manager.load_session(session_id, user_id=current_user.id)
        
        if session_data and "latest_result" in session_data:
            sandbox_id = session_data["latest_result"].get("sandbox_id")
            if sandbox_id:
                print(f"🛑 Cleaning up sandbox container: {sandbox_id}")
                try:
                    # Clean up the Docker container (stops and removes it)
                    sandbox_manager = DockerSandboxManager()
                    cleanup_success = sandbox_manager.cleanup_sandbox(sandbox_id)
                    if cleanup_success:
                        print(f"✅ Container {sandbox_id} cleaned up successfully")
                    else:
                        print(f"⚠️ Container {sandbox_id} cleanup failed")
                except Exception as container_error:
                    print(f"⚠️ Error cleaning up container {sandbox_id}: {container_error}")
                    # Continue with session deletion even if container cleanup fails
        
        # Delete the session from the session manager
        success = agent.session_manager.delete_session(session_id, user_id=current_user.id)
        
        if success:
            print(f"✅ Session {session_id} deleted successfully")
            return {"message": "Session deleted successfully", "session_id": session_id}
        else:
            print(f"❌ Failed to delete session {session_id}")
            raise HTTPException(status_code=500, detail="Failed to delete session")
            
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Error deleting session {session_id}: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error deleting session: {str(e)}")
