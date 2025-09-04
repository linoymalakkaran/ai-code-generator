# Original BAML generation
generate:
	baml-cli generate

# Docker-based development commands
.PHONY: test setup-local setup-docker dev dev-docker clean help

# Test the setup
test:
	python test-setup.py

# Setup for local development
setup-local:
	pip install -r requirements.txt
	cd frontend && npm install

# Setup for Docker development  
setup-docker:
	docker-compose -f docker/docker-compose.yml build

# Run locally (no Docker containers)
dev:
	python run-local.py

# Run with Docker Compose
dev-docker:
	cd docker && docker-compose up --build

# Clean up Docker resources
clean:
	docker-compose -f docker/docker-compose.yml down
	docker system prune -f

# Show help
help:
	@echo "Available commands:"
	@echo "  test        - Test if all dependencies are installed"
	@echo "  setup-local - Install dependencies for local development"
	@echo "  setup-docker- Build Docker images"
	@echo "  dev         - Run locally (recommended for development)"
	@echo "  dev-docker  - Run with Docker Compose"
	@echo "  clean       - Clean up Docker resources"
	@echo "  generate    - Generate BAML clients"