"""
Image Management Service
Handles Docker image operations including building and checking
"""

import io
from ..interfaces.docker_interfaces import IImageManager
from .docker_client_service import DockerClientService


class ImageManagerService(IImageManager):
    """Service for managing Docker images"""
    
    def __init__(self):
        self.client_service = DockerClientService()
    
    def image_exists(self, image_name: str) -> bool:
        """Check if Docker image exists locally"""
        try:
            client = self.client_service.get_client()
            client.images.get(image_name)
            return True
        except Exception:
            return False
    
    def build_image(self, dockerfile_content: str, tag: str) -> bool:
        """Build Docker image from Dockerfile content"""
        try:
            client = self.client_service.get_client()
            
            print(f"🔨 Building Docker image: {tag}")
            
            # Create Dockerfile object from string content
            dockerfile_obj = io.BytesIO(dockerfile_content.encode('utf-8'))
            
            # Build image
            client.images.build(
                fileobj=dockerfile_obj,
                tag=tag,
                rm=True
            )
            
            print(f"✅ Successfully built image: {tag}")
            return True
            
        except Exception as e:
            print(f"❌ Error building image {tag}: {e}")
            return False
    
    def get_default_dockerfile_content(self) -> str:
        """Get default Dockerfile content for React sandbox"""
        return '''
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
    
    def remove_image(self, image_name: str) -> bool:
        """Remove Docker image"""
        try:
            client = self.client_service.get_client()
            client.images.remove(image_name)
            print(f"🗑️ Removed image: {image_name}")
            return True
        except Exception as e:
            print(f"❌ Error removing image {image_name}: {e}")
            return False
