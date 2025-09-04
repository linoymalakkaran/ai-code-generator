#!/bin/bash

# Docker-based Lovable Clone Startup Script

echo "🚀 Starting Lovable Clone with Docker..."

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "❌ Docker is not running. Please start Docker and try again."
    exit 1
fi

# Check if docker-compose is available
if ! command -v docker-compose &> /dev/null; then
    echo "❌ docker-compose is not installed. Please install it first."
    exit 1
fi

# Create .env file for frontend if it doesn't exist
if [ ! -f frontend/.env ]; then
    echo "📝 Creating frontend .env file..."
    cat > frontend/.env << EOL
VITE_APP_SERVER_URL=http://localhost:8000
EOL
    echo "✅ Created frontend/.env"
fi

# Create .env file for Docker Compose if it doesn't exist
if [ ! -f .env ]; then
    echo "📝 Creating .env file for Docker Compose..."
    echo "Enter your Google API key:"
    read -s GOOGLE_API_KEY
    cat > .env << EOL
GOOGLE_API_KEY=$GOOGLE_API_KEY
EOL
    echo "✅ Created .env file"
fi

# Build and start services
echo "🏗️  Building and starting services..."
cd docker
docker-compose up --build

echo "🎉 Lovable Clone is running!"
echo "📱 Frontend: http://localhost:5173"
echo "🔧 Backend: http://localhost:8000"
echo ""
echo "Press Ctrl+C to stop all services"
