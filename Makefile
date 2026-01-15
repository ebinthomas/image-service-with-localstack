.PHONY: install install-dev test test-cov lint format clean \
        localstack-up localstack-down localstack-logs setup-local \
        deploy-local sam-build sam-validate help

# Default target
.DEFAULT_GOAL := help

# Python settings
PYTHON := python3
PIP := pip3
PYTEST := pytest

# AWS/SAM settings
AWS_REGION := ap-south-1
STACK_NAME := image-service
LOCALSTACK_ENDPOINT := http://localhost:4566

# =============================================================================
# Installation
# =============================================================================

install: ## Install production dependencies
	$(PIP) install -r requirements.txt

install-dev: ## Install development dependencies
	$(PIP) install -r requirements-dev.txt

# =============================================================================
# Testing
# =============================================================================

test: ## Run unit tests
	$(PYTEST) tests/ -v

test-cov: ## Run tests with coverage report
	$(PYTEST) tests/ -v --cov=src --cov-report=term-missing --cov-report=html

test-fast: ## Run tests without coverage (faster)
	$(PYTEST) tests/ -v --no-cov

# =============================================================================
# Code Quality
# =============================================================================

lint: ## Run linters (flake8, mypy)
	flake8 src/ tests/ --max-line-length=120 --ignore=E501
	mypy src/ --ignore-missing-imports

format: ## Format code with black
	black src/ tests/ --line-length=120

format-check: ## Check code formatting without changes
	black src/ tests/ --line-length=120 --check

# =============================================================================
# LocalStack
# =============================================================================

localstack-up: ## Start LocalStack in background
	docker-compose up -d
	@echo "Waiting for LocalStack to be ready..."
	@sleep 10
	@echo "LocalStack is running at $(LOCALSTACK_ENDPOINT)"

localstack-down: ## Stop LocalStack
	docker-compose down

localstack-logs: ## Show LocalStack logs
	docker-compose logs -f localstack

localstack-status: ## Check LocalStack health
	@curl -s $(LOCALSTACK_ENDPOINT)/_localstack/health | python3 -m json.tool

setup-local: localstack-up ## Setup LocalStack with required resources
	@echo "Setting up LocalStack resources..."
	@chmod +x scripts/init-localstack.sh
	@./scripts/init-localstack.sh
	@echo ""
	@echo "LocalStack setup complete!"
	@echo "S3 Bucket: image-service-bucket"
	@echo "DynamoDB Table: image-metadata"
	@echo "Endpoint: $(LOCALSTACK_ENDPOINT)"

# =============================================================================
# SAM (Serverless Application Model)
# =============================================================================

sam-validate: ## Validate SAM template
	sam validate --template template.yaml

sam-build: ## Build SAM application
	sam build --template template.yaml

deploy-local: sam-build ## Deploy to LocalStack using SAM
	@echo "Deploying to LocalStack..."
	sam local start-api \
		--docker-network image-service_image-service-network \
		--env-vars env-local.json \
		--port 3000

sam-local-invoke: ## Invoke a function locally (usage: make sam-local-invoke FUNC=GetUploadUrlFunction)
	sam local invoke $(FUNC) \
		--docker-network image-service_image-service-network \
		--env-vars env-local.json \
		--event events/$(EVENT).json

# =============================================================================
# Cleanup
# =============================================================================

clean: ## Clean up build artifacts and cache
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "htmlcov" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".aws-sam" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name ".coverage" -delete 2>/dev/null || true
	@echo "Cleanup complete!"

clean-all: clean localstack-down ## Clean everything including LocalStack

# =============================================================================
# Development Helpers
# =============================================================================

create-env: ## Create env-local.json for local development
	@echo '{\n  "Parameters": {\n    "AWS_ENDPOINT_URL": "http://host.docker.internal:4566",\n    "S3_BUCKET_NAME": "image-service-bucket",\n    "DYNAMODB_TABLE_NAME": "image-metadata",\n    "CDN_DOMAIN": "",\n    "AWS_REGION": "ap-south-1"\n  }\n}' > env-local.json
	@echo "Created env-local.json"

# =============================================================================
# Help
# =============================================================================

help: ## Show this help message
	@echo "Image Service - Makefile Commands"
	@echo ""
	@echo "Usage: make [target]"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

