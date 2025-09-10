"""
Project Structure Service
Handles creation of different project types and templates
"""

import logging
import shutil
from pathlib import Path
from typing import Dict, Optional
from ..interfaces.container_interfaces import IProjectStructure

logger = logging.getLogger(__name__)


class ProjectStructureService(IProjectStructure):
    """Service for creating project structures and templates"""
    
    def __init__(self):
        self.frontend_template_path = Path("./frontend")
    
    def create_base_project(self, session_dir: Path, project_type: str = "react-vite") -> bool:
        """Create base project structure based on type"""
        try:
            if project_type == "react-vite":
                return self._create_react_vite_project(session_dir)
            elif project_type == "next-js":
                return self._create_nextjs_project(session_dir)
            elif project_type == "vue-vite":
                return self._create_vue_vite_project(session_dir)
            elif project_type == "vanilla-js":
                return self._create_vanilla_js_project(session_dir)
            else:
                logger.warning(f"⚠️ Unknown project type: {project_type}, defaulting to react-vite")
                return self._create_react_vite_project(session_dir)
                
        except Exception as e:
            logger.error(f"❌ Error creating {project_type} project: {e}")
            return False
    
    def get_template_files(self, project_type: str) -> Dict[str, str]:
        """Get template files for a specific project type"""
        templates = {
            "react-vite": self._get_react_vite_templates(),
            "next-js": self._get_nextjs_templates(),
            "vue-vite": self._get_vue_vite_templates(),
            "vanilla-js": self._get_vanilla_js_templates()
        }
        
        return templates.get(project_type, self._get_react_vite_templates())
    
    def _create_react_vite_project(self, session_dir: Path) -> bool:
        """Create React + Vite project structure"""
        try:
            # Create directory structure
            directories = [
                "src",
                "src/components",
                "src/components/ui", 
                "src/lib",
                "src/hooks",
                "src/utils",
                "public"
            ]
            
            for dir_path in directories:
                (session_dir / dir_path).mkdir(parents=True, exist_ok=True)
            
            # Copy template files if they exist
            self._copy_template_files(session_dir)
            
            # Create React-specific files
            templates = self._get_react_vite_templates()
            for file_path, content in templates.items():
                full_path = session_dir / file_path
                full_path.parent.mkdir(parents=True, exist_ok=True)
                with open(full_path, 'w', encoding='utf-8') as f:
                    f.write(content)
            
            logger.info(f"✅ Created React + Vite project structure in {session_dir}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error creating React project: {e}")
            return False
    
    def _create_nextjs_project(self, session_dir: Path) -> bool:
        """Create Next.js project structure"""
        try:
            # Create Next.js directory structure
            directories = [
                "src",
                "src/app",
                "src/components",
                "src/lib",
                "public"
            ]
            
            for dir_path in directories:
                (session_dir / dir_path).mkdir(parents=True, exist_ok=True)
            
            # Create Next.js specific files
            templates = self._get_nextjs_templates()
            for file_path, content in templates.items():
                full_path = session_dir / file_path
                full_path.parent.mkdir(parents=True, exist_ok=True)
                with open(full_path, 'w', encoding='utf-8') as f:
                    f.write(content)
            
            logger.info(f"✅ Created Next.js project structure in {session_dir}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error creating Next.js project: {e}")
            return False
    
    def _create_vue_vite_project(self, session_dir: Path) -> bool:
        """Create Vue + Vite project structure"""
        try:
            # Create Vue directory structure
            directories = [
                "src",
                "src/components",
                "src/views",
                "src/composables",
                "src/stores",
                "public"
            ]
            
            for dir_path in directories:
                (session_dir / dir_path).mkdir(parents=True, exist_ok=True)
            
            # Create Vue specific files
            templates = self._get_vue_vite_templates()
            for file_path, content in templates.items():
                full_path = session_dir / file_path
                full_path.parent.mkdir(parents=True, exist_ok=True)
                with open(full_path, 'w', encoding='utf-8') as f:
                    f.write(content)
            
            logger.info(f"✅ Created Vue + Vite project structure in {session_dir}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error creating Vue project: {e}")
            return False
    
    def _create_vanilla_js_project(self, session_dir: Path) -> bool:
        """Create Vanilla JavaScript project structure"""
        try:
            # Create simple directory structure
            directories = ["src", "public"]
            
            for dir_path in directories:
                (session_dir / dir_path).mkdir(parents=True, exist_ok=True)
            
            # Create Vanilla JS files
            templates = self._get_vanilla_js_templates()
            for file_path, content in templates.items():
                full_path = session_dir / file_path
                full_path.parent.mkdir(parents=True, exist_ok=True)
                with open(full_path, 'w', encoding='utf-8') as f:
                    f.write(content)
            
            logger.info(f"✅ Created Vanilla JS project structure in {session_dir}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error creating Vanilla JS project: {e}")
            return False
    
    def _copy_template_files(self, session_dir: Path):
        """Copy template files from frontend directory if it exists"""
        if not self.frontend_template_path.exists():
            return
        
        # Essential files to copy
        essential_files = [
            "package.json",
            "vite.config.ts",
            "tsconfig.json", 
            "tsconfig.app.json",
            "tsconfig.node.json",
            "tailwind.config.js",
            "postcss.config.js",
            "components.json"
        ]
        
        for file_name in essential_files:
            src_file = self.frontend_template_path / file_name
            if src_file.exists():
                try:
                    shutil.copy2(src_file, session_dir / file_name)
                    logger.debug(f"📋 Copied {file_name}")
                except Exception as e:
                    logger.warning(f"⚠️ Failed to copy {file_name}: {e}")
    
    def _get_react_vite_templates(self) -> Dict[str, str]:
        """Get React + Vite template files"""
        return {
            "index.html": '''<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <link rel="icon" type="image/svg+xml" href="/vite.svg" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>AI Generated App</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>''',
            
            "src/main.tsx": '''import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App.tsx'
import './index.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)''',
            
            "src/App.tsx": '''function App() {
  return (
    <div className="min-h-screen bg-gray-100 flex items-center justify-center">
      <div className="text-center">
        <h1 className="text-4xl font-bold text-gray-900 mb-4">
          Welcome to Your AI Generated App
        </h1>
        <p className="text-gray-600">
          Your app is being generated. Please wait...
        </p>
      </div>
    </div>
  )
}

export default App''',
            
            "src/index.css": '''@tailwind base;
@tailwind components;
@tailwind utilities;

body {
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', 'Oxygen',
    'Ubuntu', 'Cantarell', 'Fira Sans', 'Droid Sans', 'Helvetica Neue',
    sans-serif;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}'''
        }
    
    def _get_nextjs_templates(self) -> Dict[str, str]:
        """Get Next.js template files"""
        return {
            "package.json": '''{
  "name": "nextjs-app",
  "version": "0.1.0",
  "private": true,
  "scripts": {
    "dev": "next dev",
    "build": "next build",
    "start": "next start",
    "lint": "next lint"
  },
  "dependencies": {
    "react": "^18",
    "react-dom": "^18",
    "next": "14"
  },
  "devDependencies": {
    "typescript": "^5",
    "@types/node": "^20",
    "@types/react": "^18",
    "@types/react-dom": "^18",
    "tailwindcss": "^3.4.0",
    "eslint": "^8",
    "eslint-config-next": "14"
  }
}''',
            
            "src/app/page.tsx": '''export default function Home() {
  return (
    <main className="min-h-screen bg-gray-100 flex items-center justify-center">
      <div className="text-center">
        <h1 className="text-4xl font-bold text-gray-900 mb-4">
          Welcome to Your Next.js App
        </h1>
        <p className="text-gray-600">
          Your app is being generated. Please wait...
        </p>
      </div>
    </main>
  )
}''',
            
            "src/app/layout.tsx": '''import type { Metadata } from 'next'
import './globals.css'

export const metadata: Metadata = {
  title: 'AI Generated App',
  description: 'Generated by AI',
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  )
}''',
            
            "src/app/globals.css": '''@tailwind base;
@tailwind components;
@tailwind utilities;'''
        }
    
    def _get_vue_vite_templates(self) -> Dict[str, str]:
        """Get Vue + Vite template files"""
        return {
            "index.html": '''<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="UTF-8">
    <link rel="icon" href="/favicon.ico">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AI Generated Vue App</title>
  </head>
  <body>
    <div id="app"></div>
    <script type="module" src="/src/main.ts"></script>
  </body>
</html>''',
            
            "src/main.ts": '''import { createApp } from 'vue'
import App from './App.vue'

createApp(App).mount('#app')''',
            
            "src/App.vue": '''<template>
  <div class="min-h-screen bg-gray-100 flex items-center justify-center">
    <div class="text-center">
      <h1 class="text-4xl font-bold text-gray-900 mb-4">
        Welcome to Your Vue App
      </h1>
      <p class="text-gray-600">
        Your app is being generated. Please wait...
      </p>
    </div>
  </div>
</template>

<script setup lang="ts">
// Component logic here
</script>

<style>
@import 'tailwindcss/base';
@import 'tailwindcss/components';
@import 'tailwindcss/utilities';
</style>'''
        }
    
    def _get_vanilla_js_templates(self) -> Dict[str, str]:
        """Get Vanilla JavaScript template files"""
        return {
            "index.html": '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AI Generated App</title>
    <link rel="stylesheet" href="src/style.css">
</head>
<body>
    <div class="container">
        <h1>Welcome to Your Vanilla JS App</h1>
        <p>Your app is being generated. Please wait...</p>
    </div>
    <script src="src/script.js"></script>
</body>
</html>''',
            
            "src/style.css": '''* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}

body {
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    background-color: #f5f5f5;
    min-height: 100vh;
    display: flex;
    align-items: center;
    justify-content: center;
}

.container {
    text-align: center;
    padding: 2rem;
    background: white;
    border-radius: 8px;
    box-shadow: 0 2px 10px rgba(0,0,0,0.1);
}

h1 {
    color: #333;
    margin-bottom: 1rem;
    font-size: 2rem;
}

p {
    color: #666;
    font-size: 1.1rem;
}''',
            
            "src/script.js": '''console.log("Vanilla JS App Ready!");

// Add your JavaScript code here
document.addEventListener('DOMContentLoaded', function() {
    console.log("DOM loaded successfully");
});''',
            
            "package.json": '''{
  "name": "vanilla-js-app",
  "version": "1.0.0",
  "description": "AI Generated Vanilla JavaScript App",
  "main": "index.html",
  "scripts": {
    "dev": "http-server -p 3000 -a 0.0.0.0",
    "start": "http-server -p 3000 -a 0.0.0.0"
  },
  "devDependencies": {
    "http-server": "^14.0.0"
  }
}'''
        }
