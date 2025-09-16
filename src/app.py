"""
Main application factory using Factory Pattern and Dependency Injection.
"""
import sys
from dotenv import load_dotenv
load_dotenv()
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Add project root and src directory to Python path for imports
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from routes.session_routes import router as session_router
from routes.websocket_routes import router as websocket_router
from routes.auth_routes import router as auth_router


class ApplicationFactory:
    """Factory class for creating and configuring the FastAPI application."""
    
    @staticmethod
    def create_app() -> FastAPI:
        """Create and configure the FastAPI application."""
        app = FastAPI(title="Lovable Clone Docker Server")
        
        # Add CORS middleware
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],  # In production, specify exact origins
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
        
        # Include routers
        app.include_router(session_router)
        app.include_router(websocket_router)
        app.include_router(auth_router)
        
        # Add health check endpoints
        ApplicationFactory._add_health_endpoints(app)
        
        # Add startup event to initialize Redis subscriber
        @app.on_event("startup")
        async def startup_event():
            """Initialize Redis subscriber on startup."""
            try:
                print("🚀 Starting Redis subscriber on server startup...")
                # Import here to avoid circular imports
                from managers.concurrent_connection_manager import concurrent_connection_manager
                print("✅ Imported concurrent_connection_manager")
                concurrent_connection_manager._ensure_redis_subscriber()
                print("✅ Redis subscriber started successfully")
            except Exception as e:
                print(f"❌ Failed to start Redis subscriber: {e}")
                import traceback
                traceback.print_exc()
        
        return app
    
    @staticmethod
    def _add_health_endpoints(app: FastAPI):
        """Add health check endpoints to the application."""
        
        @app.get("/health")
        async def health_check():
            return {"status": "healthy"}

        @app.get("/")
        async def root():
            return {"message": "ADP0 Docker Server is running"}



def create_application() -> FastAPI:
    """Create the FastAPI application using the factory."""
    return ApplicationFactory.create_app()
