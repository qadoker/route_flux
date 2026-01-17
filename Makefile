# RouteFlux Makefile

.PHONY: install run dev test clean kill restart

# Default port
PORT ?= 8000

# Install dependencies
install:
	pip install -r requirements.txt

# Run the server (auto-kills existing if running)
run:
	python run.py run --port $(PORT)

# Kill the server
kill:
	python run.py kill --port $(PORT)

# Restart the server
restart:
	python run.py restart --port $(PORT)

# Run with auto-reload (development) - kills existing first
dev:
	@python run.py kill --port $(PORT) 2>/dev/null || true
	uvicorn backend.main:app --reload --host 0.0.0.0 --port $(PORT)

# Run tests
test:
	pytest tests/ -v

# Generate video from GPX file (CLI)
# Usage: make video GPX=path/to/file.gpx
video:
	python -m backend.video_generator $(GPX)

# Clean temporary files
clean:
	rm -rf temp_frames/
	rm -rf output/
	rm -rf __pycache__
	rm -rf backend/__pycache__
	find . -name "*.pyc" -delete

# Create virtual environment
venv:
	python -m venv .venv
	@echo "Activate with: source .venv/bin/activate"

# Help
help:
	@echo "RouteFlux Commands:"
	@echo "  make run      - Start the server (auto-kills existing)"
	@echo "  make kill     - Stop the server"
	@echo "  make restart  - Restart the server"
	@echo "  make dev      - Start with auto-reload"
	@echo "  make install  - Install dependencies"
	@echo "  make test     - Run tests"
	@echo "  make clean    - Clean temp files"
	@echo "  make video GPX=<file> - Generate video from GPX"
	@echo ""
	@echo "Options:"
	@echo "  PORT=8080     - Use custom port (default: 8000)"
