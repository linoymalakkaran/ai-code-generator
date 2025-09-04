@echo off
REM Docker-based Lovable Clone Startup Script for Windows

echo 🚀 Starting Lovable Clone with Docker...

REM Check if Docker is running
docker info >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ Docker is not running. Please start Docker and try again.
    exit /b 1
)

REM Check if docker-compose is available
docker-compose --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ docker-compose is not installed. Please install it first.
    exit /b 1
)

REM Create .env file for frontend if it doesn't exist
if not exist "frontend\.env" (
    echo 📝 Creating frontend .env file...
    echo VITE_APP_SERVER_URL=http://localhost:8000 > frontend\.env
    echo ✅ Created frontend\.env
)

REM Create .env file for Docker Compose if it doesn't exist or if API key is placeholder
if not exist ".env" (
    echo 📝 Creating .env file for Docker Compose...
    set /p GOOGLE_API_KEY="Enter your Google API key: "
    echo GOOGLE_API_KEY=%GOOGLE_API_KEY% > .env
    echo ✅ Created .env file
) else (
    findstr /C:"YOUR_GOOGLE_API_KEY_HERE" .env >nul
    if not errorlevel 1 (
        echo 🔑 Please update your Google API key...
        set /p GOOGLE_API_KEY="Enter your Google API key: "
        echo GOOGLE_API_KEY=%GOOGLE_API_KEY% > .env
        echo ✅ Updated .env file with new API key
    )
)

REM Build and start services
echo 🏗️  Building and starting services...
docker-compose -f docker/docker-compose.yml up --build

echo 🎉 Lovable Clone is running!
echo 📱 Frontend: http://localhost:5173
echo 🔧 Backend: http://localhost:8000
echo.
echo Press Ctrl+C to stop all services
