# Lovable Clone - Docker-Based Setup

This guide shows how to run the Lovable Clone using Docker instead of Beam cloud services.

## Architecture Changes

The original project relied on Beam cloud services for:
- Hosting the main application server
- Creating sandbox environments for React previews
- WebSocket real-time communication

This Docker-based version replaces these with:
- **Local FastAPI server** - Handles WebSocket communication and AI model calls
- **Docker containers** - Creates isolated sandbox environments for React previews
- **Docker Compose** - Orchestrates the entire application stack

## Prerequisites

- Python 3.12+
- Node.js 20+
- Docker Desktop
- Docker Compose
- OpenAI API key

## Quick Start

### Option 1: Docker Compose (Recommended)

1. **Set up environment variables**
   ```bash
   # Create .env file in the root directory
   echo "GOOGLE_API_KEY=your-openai-api-key" > .env
   
   # Create frontend .env file
   echo "VITE_APP_SERVER_URL=http://localhost:8000" > frontend/.env
   ```

2. **Start with Docker Compose**
   ```bash
   # On Windows
   start-docker.bat
   
   # On Linux/Mac
   chmod +x start-docker.sh
   ./start-docker.sh
   ```

3. **Access the application**
   - Frontend: http://localhost:5173
   - Backend API: http://localhost:8000
   - WebSocket: ws://localhost:8000/ws/{session_id}

### Option 2: Local Development

For easier development and debugging:

1. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   cd frontend && npm install
   ```

2. **Start the backend**
   ```bash
   python run-local.py
   ```

3. **Start the frontend** (in another terminal)
   ```bash
   cd frontend
   npm run dev
   ```

## How It Works

### Sandbox Creation
- When a user starts a new project, the server creates a new Docker container
- Each container runs a Node.js environment with React + Vite + shadcn/ui
- Containers are dynamically assigned ports and accessible via localhost

### Code Editing
- The AI agent receives user feedback and generates code changes
- Code is uploaded to the sandbox container using Docker's file copy APIs
- Changes are immediately reflected in the running React application

### WebSocket Communication
- FastAPI handles WebSocket connections for real-time communication
- Each user session gets a unique WebSocket connection
- Messages are streamed between the frontend and AI agent

## Project Structure

```
├── docker/                    # Docker configuration
│   ├── Dockerfile.sandbox     # React sandbox container
│   ├── Dockerfile.server      # Main server container
│   ├── Dockerfile.frontend    # Frontend container
│   └── docker-compose.yml     # Orchestration
├── src/
│   ├── server.py             # FastAPI server (replaces Beam)
│   ├── docker_tools.py       # Docker sandbox management
│   ├── agent.py              # AI agent (modified for local use)
│   └── tools.py              # Original Beam tools (for reference)
├── frontend/                 # React frontend (minimal changes)
├── start-docker.bat          # Windows startup script
├── start-docker.sh           # Linux/Mac startup script
└── run-local.py              # Local development runner
```

## Configuration

### Environment Variables

**Root .env file:**
```bash
GOOGLE_API_KEY=your-openai-api-key
```

**frontend/.env file:**
```bash
VITE_APP_SERVER_URL=http://localhost:8000
```

### Docker Configuration

The `docker-compose.yml` file orchestrates:
- **app-server**: Main FastAPI application
- **frontend**: React development server
- **Shared network**: Allows communication between services

## API Changes

### WebSocket Endpoint
- **Old**: `wss://beam-websocket-url?auth_token=token`
- **New**: `ws://localhost:8000/ws/{session_id}`

### Authentication
- **Old**: Beam token-based authentication
- **New**: No authentication (local development)

## Development Notes

### Adding Features
1. Modify `src/server.py` for API changes
2. Update `src/docker_tools.py` for sandbox management
3. Frontend changes work the same as before

### Debugging
- Server logs: Check Docker Compose output
- Container logs: `docker logs <container_name>`
- WebSocket: Use browser dev tools

### Performance
- Containers are kept warm for 5 minutes after last use
- Multiple projects can run simultaneously on different ports
- Resource usage depends on number of active sandboxes

## Troubleshooting

### Docker Issues
```bash
# Check Docker status
docker info

# Restart Docker service
# Windows: Restart Docker Desktop
# Linux: sudo systemctl restart docker
```

### Port Conflicts
```bash
# Check what's using port 8000
netstat -an | grep 8000

# Change port in docker-compose.yml if needed
```

### Container Cleanup
```bash
# Stop all containers
docker-compose down

# Remove unused containers and images
docker system prune -f
```

## Migration from Beam

If you have an existing Beam-based setup:

1. **Keep your BAML configuration** - No changes needed
2. **Update environment variables** - Remove Beam-specific vars
3. **Install Docker** - Replace Beam cloud dependency
4. **Test locally** - Verify everything works before deploying

The core AI functionality remains unchanged - only the infrastructure is different.

## Production Deployment

For production deployment:
1. Use a proper reverse proxy (nginx)
2. Add SSL/TLS certificates
3. Implement proper authentication
4. Use Docker secrets for sensitive data
5. Set up container monitoring and logging

## Contributing

When contributing to the Docker-based version:
1. Test changes with both Docker Compose and local development
2. Update documentation for any new environment variables
3. Ensure containers clean up properly after use
