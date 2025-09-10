"""
Docker Sandbox Factory
Implements Factory Pattern for creating different types of sandbox environments
"""

from enum import Enum
from typing import Dict, Any
from ..managers.sandbox_manager import DockerSandboxManager
from ..services.image_service import ImageManagerService


class SandboxType(Enum):
    """Enumeration of supported sandbox types"""
    REACT_VITE = "react-vite"
    REACT_NEXTJS = "react-nextjs"
    VUE_VITE = "vue-vite"
    VANILLA_JS = "vanilla-js"
    PYTHON_FLASK = "python-flask"
    NODE_EXPRESS = "node-express"


class DockerSandboxFactory:
    """
    Factory class for creating different types of development sandboxes.
    Implements Factory Pattern to encapsulate sandbox creation logic.
    """
    
    def __init__(self):
        self.sandbox_manager = DockerSandboxManager()
        self.image_service = ImageManagerService()
    
    def create_sandbox(self, sandbox_type: SandboxType, **kwargs) -> Dict[str, Any]:
        """Create a sandbox of the specified type"""
        
        print(f"🏭 Creating {sandbox_type.value} sandbox...")
        
        if sandbox_type == SandboxType.REACT_VITE:
            return self._create_react_vite_sandbox(**kwargs)
        elif sandbox_type == SandboxType.REACT_NEXTJS:
            return self._create_react_nextjs_sandbox(**kwargs)
        elif sandbox_type == SandboxType.VUE_VITE:
            return self._create_vue_vite_sandbox(**kwargs)
        elif sandbox_type == SandboxType.VANILLA_JS:
            return self._create_vanilla_js_sandbox(**kwargs)
        elif sandbox_type == SandboxType.PYTHON_FLASK:
            return self._create_python_flask_sandbox(**kwargs)
        elif sandbox_type == SandboxType.NODE_EXPRESS:
            return self._create_node_express_sandbox(**kwargs)
        else:
            raise ValueError(f"Unsupported sandbox type: {sandbox_type}")
    
    def _create_react_vite_sandbox(self, **kwargs) -> Dict[str, Any]:
        """Create React + Vite sandbox (default implementation)"""
        return self.sandbox_manager.create_app_environment()
    
    def _create_react_nextjs_sandbox(self, **kwargs) -> Dict[str, Any]:
        """Create React + Next.js sandbox"""
        # Custom Dockerfile for Next.js
        dockerfile_content = """
FROM node:20-alpine

RUN apk add --no-cache git curl

WORKDIR /app

# Create Next.js app
RUN npx create-next-app@latest . --typescript --tailwind --eslint --app --src-dir --import-alias "@/*" --use-npm

# Install additional packages
RUN npm install @radix-ui/react-icons lucide-react

EXPOSE 3000

CMD ["npm", "run", "dev"]
"""
        
        # Build custom image
        image_tag = "adp-nextjs:latest"
        if not self.image_service.image_exists(image_tag):
            if not self.image_service.build_image(dockerfile_content, image_tag):
                raise RuntimeError("Failed to build Next.js image")
        
        # Use custom image (would need to modify environment service)
        return self.sandbox_manager.create_app_environment()
    
    def _create_vue_vite_sandbox(self, **kwargs) -> Dict[str, Any]:
        """Create Vue + Vite sandbox"""
        dockerfile_content = """
FROM node:20-alpine

RUN apk add --no-cache git curl

WORKDIR /app

# Create Vue app
RUN npm create vue@latest . -- --typescript --jsx --router --pinia --eslint --prettier
RUN npm install

EXPOSE 3000

CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "3000"]
"""
        
        image_tag = "adp-vue:latest"
        if not self.image_service.image_exists(image_tag):
            if not self.image_service.build_image(dockerfile_content, image_tag):
                raise RuntimeError("Failed to build Vue image")
        
        return self.sandbox_manager.create_app_environment()
    
    def _create_vanilla_js_sandbox(self, **kwargs) -> Dict[str, Any]:
        """Create Vanilla JavaScript sandbox"""
        dockerfile_content = """
FROM node:20-alpine

RUN apk add --no-cache git curl

WORKDIR /app

# Create basic HTML/JS/CSS structure
RUN echo '<!DOCTYPE html><html><head><title>Sandbox</title><link rel="stylesheet" href="style.css"></head><body><h1>Vanilla JS Sandbox</h1><script src="script.js"></script></body></html>' > index.html
RUN echo 'body { font-family: Arial, sans-serif; margin: 2rem; }' > style.css
RUN echo 'console.log("Vanilla JS Sandbox Ready!");' > script.js

# Install a simple HTTP server
RUN npm install -g http-server

EXPOSE 3000

CMD ["http-server", "-p", "3000", "-a", "0.0.0.0"]
"""
        
        image_tag = "adp-vanilla:latest"
        if not self.image_service.image_exists(image_tag):
            if not self.image_service.build_image(dockerfile_content, image_tag):
                raise RuntimeError("Failed to build Vanilla JS image")
        
        return self.sandbox_manager.create_app_environment()
    
    def _create_python_flask_sandbox(self, **kwargs) -> Dict[str, Any]:
        """Create Python Flask sandbox"""
        dockerfile_content = """
FROM python:3.11-alpine

RUN apk add --no-cache git curl

WORKDIR /app

# Install Flask and common dependencies
RUN pip install flask flask-cors requests

# Create basic Flask app
RUN echo 'from flask import Flask, render_template_string\nfrom flask_cors import CORS\n\napp = Flask(__name__)\nCORS(app)\n\n@app.route("/")\ndef home():\n    return render_template_string("<h1>Flask Sandbox</h1><p>Ready for development!</p>")\n\nif __name__ == "__main__":\n    app.run(host="0.0.0.0", port=3000, debug=True)' > app.py

EXPOSE 3000

CMD ["python", "app.py"]
"""
        
        image_tag = "adp-flask:latest"
        if not self.image_service.image_exists(image_tag):
            if not self.image_service.build_image(dockerfile_content, image_tag):
                raise RuntimeError("Failed to build Flask image")
        
        return self.sandbox_manager.create_app_environment()
    
    def _create_node_express_sandbox(self, **kwargs) -> Dict[str, Any]:
        """Create Node.js Express sandbox"""
        dockerfile_content = """
FROM node:20-alpine

RUN apk add --no-cache git curl

WORKDIR /app

# Initialize npm project and install Express
RUN npm init -y
RUN npm install express cors helmet

# Create basic Express server
RUN echo 'const express = require("express");\nconst cors = require("cors");\nconst helmet = require("helmet");\n\nconst app = express();\n\napp.use(helmet());\napp.use(cors());\napp.use(express.json());\n\napp.get("/", (req, res) => {\n  res.send("<h1>Express Sandbox</h1><p>Ready for development!</p>");\n});\n\nconst PORT = process.env.PORT || 3000;\napp.listen(PORT, "0.0.0.0", () => {\n  console.log(`Server running on port ${PORT}`);\n});' > server.js

EXPOSE 3000

CMD ["node", "server.js"]
"""
        
        image_tag = "adp-express:latest"
        if not self.image_service.image_exists(image_tag):
            if not self.image_service.build_image(dockerfile_content, image_tag):
                raise RuntimeError("Failed to build Express image")
        
        return self.sandbox_manager.create_app_environment()
    
    def get_supported_types(self) -> list:
        """Get list of supported sandbox types"""
        return [sandbox_type.value for sandbox_type in SandboxType]
    
    def get_type_info(self, sandbox_type: SandboxType) -> Dict[str, str]:
        """Get information about a specific sandbox type"""
        type_info = {
            SandboxType.REACT_VITE: {
                "name": "React + Vite",
                "description": "Modern React development with Vite bundler",
                "technologies": "React, TypeScript, Vite, Tailwind CSS"
            },
            SandboxType.REACT_NEXTJS: {
                "name": "React + Next.js",
                "description": "Full-stack React framework with SSR support",
                "technologies": "React, Next.js, TypeScript, Tailwind CSS"
            },
            SandboxType.VUE_VITE: {
                "name": "Vue + Vite",
                "description": "Progressive Vue.js framework with Vite",
                "technologies": "Vue.js, TypeScript, Vite, Pinia"
            },
            SandboxType.VANILLA_JS: {
                "name": "Vanilla JavaScript",
                "description": "Pure HTML, CSS, and JavaScript environment",
                "technologies": "HTML5, CSS3, JavaScript ES6+"
            },
            SandboxType.PYTHON_FLASK: {
                "name": "Python Flask",
                "description": "Lightweight Python web framework",
                "technologies": "Python, Flask, CORS support"
            },
            SandboxType.NODE_EXPRESS: {
                "name": "Node.js Express",
                "description": "Fast, minimalist web framework for Node.js",
                "technologies": "Node.js, Express, CORS, Helmet"
            }
        }
        
        return type_info.get(sandbox_type, {"name": "Unknown", "description": "Unknown type"})
