#!/bin/bash
# Deployment script for Legal RAG System

set -e

echo "Legal RAG System Deployment Script"
echo "==================================="

# Check prerequisites
echo "Checking prerequisites..."
if ! command -v docker &> /dev/null; then
    echo "Docker is not installed. Please install Docker first."
    exit 1
fi

if docker compose version &> /dev/null; then
    COMPOSE_CMD="docker compose"
elif command -v docker-compose &> /dev/null; then
    COMPOSE_CMD="docker-compose"
else
    echo "Docker Compose is not installed. Please install Docker Compose first."
    exit 1
fi

# Load environment
if [ ! -f .env ]; then
    echo "Error: .env file not found. Please create it from .env.example"
    exit 1
fi

echo "Environment file loaded"

# Build images
echo "Building Docker images..."
$COMPOSE_CMD build

# Stop existing containers if running
echo "Stopping existing containers..."
$COMPOSE_CMD down || true

# Start services
echo "Starting services..."
$COMPOSE_CMD up -d

# Wait for service to be ready
echo "Waiting for service to be ready..."
for i in {1..30}; do
    if curl -f http://localhost:8000/health > /dev/null 2>&1; then
        echo "Service is healthy!"
        break
    fi
    if [ $i -eq 30 ]; then
        echo "Service failed to start"
        $COMPOSE_CMD logs
        exit 1
    fi
    echo "Attempt $i/30..."
    sleep 2
done

# Run migrations/setup if needed
echo "System is ready!"
echo "API Documentation: http://localhost:8000/docs"
echo "Health Check: http://localhost:8000/health"

$COMPOSE_CMD ps
