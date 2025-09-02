#!/bin/bash

# Production startup script for AI-Powered Train Traffic Control System
# This script starts all necessary services for production deployment

set -e  # Exit on any error

# Configuration
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV_DIR="$PROJECT_DIR/venv"
LOG_DIR="$PROJECT_DIR/logs"
DATA_DIR="$PROJECT_DIR/data"
PID_DIR="$PROJECT_DIR/pids"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging function
log() {
    echo -e "${GREEN}[$(date '+%Y-%m-%d %H:%M:%S')]${NC} $1"
}

error() {
    echo -e "${RED}[$(date '+%Y-%m-%d %H:%M:%S')] ERROR:${NC} $1" >&2
}

warning() {
    echo -e "${YELLOW}[$(date '+%Y-%m-%d %H:%M:%S')] WARNING:${NC} $1"
}

info() {
    echo -e "${BLUE}[$(date '+%Y-%m-%d %H:%M:%S')] INFO:${NC} $1"
}

# Check if running as root
if [[ $EUID -eq 0 ]]; then
   error "This script should not be run as root for security reasons"
   exit 1
fi

# Create necessary directories
create_directories() {
    log "Creating necessary directories..."
    mkdir -p "$LOG_DIR" "$DATA_DIR" "$PID_DIR" "$PROJECT_DIR/models/saved_models"
    chmod 755 "$LOG_DIR" "$DATA_DIR" "$PID_DIR"
}

# Check system requirements
check_requirements() {
    log "Checking system requirements..."
    
    # Check Python version
    if ! command -v python3 &> /dev/null; then
        error "Python 3 is not installed"
        exit 1
    fi
    
    python_version=$(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
    if [[ $(echo "$python_version < 3.9" | bc -l) ]]; then
        error "Python 3.9 or higher is required (found: $python_version)"
        exit 1
    fi
    
    # Check virtual environment
    if [[ ! -d "$VENV_DIR" ]]; then
        error "Virtual environment not found at $VENV_DIR"
        error "Please run: python3 -m venv $VENV_DIR"
        exit 1
    fi
    
    # Check disk space (minimum 1GB free)
    available_space=$(df "$PROJECT_DIR" | awk 'NR==2 {print $4}')
    if [[ $available_space -lt 1048576 ]]; then  # 1GB in KB
        warning "Low disk space: $(($available_space / 1024))MB available"
    fi
    
    # Check memory (minimum 4GB)
    total_mem=$(free -m | awk 'NR==2{print $2}')
    if [[ $total_mem -lt 4096 ]]; then
        warning "Low memory: ${total_mem}MB total (4GB recommended)"
    fi
    
    info "System requirements check passed"
}

# Activate virtual environment
activate_venv() {
    log "Activating virtual environment..."
    source "$VENV_DIR/bin/activate"
    
    # Verify activation
    if [[ "$VIRTUAL_ENV" != "$VENV_DIR" ]]; then
        error "Failed to activate virtual environment"
        exit 1
    fi
    
    info "Virtual environment activated: $VIRTUAL_ENV"
}

# Check and install dependencies
check_dependencies() {
    log "Checking Python dependencies..."
    
    if [[ ! -f "$PROJECT_DIR/requirements.txt" ]]; then
        error "requirements.txt not found"
        exit 1
    fi
    
    # Check if all packages are installed
    if ! pip check &> /dev/null; then
        warning "Some dependencies may be missing or incompatible"
        info "Installing/updating dependencies..."
        pip install -r "$PROJECT_DIR/requirements.txt" --upgrade
    fi
    
    info "Dependencies check completed"
}

# Initialize database
init_database() {
    log "Initializing database..."
    
    cd "$PROJECT_DIR"
    
    # Check if database exists and is accessible
    if python3 -c "
import asyncio
import sys
sys.path.append('.')
from app.data_manager import DataManager

async def test_db():
    try:
        dm = DataManager()
        await dm.initialize()
        await dm.close()
        return True
    except Exception as e:
        print(f'Database error: {e}')
        return False

result = asyncio.run(test_db())
sys.exit(0 if result else 1)
" 2>/dev/null; then
        info "Database is accessible"
    else
        warning "Database initialization required"
        python3 -c "
import asyncio
import sys
sys.path.append('.')
from app.data_manager import DataManager

async def init_db():
    dm = DataManager()
    await dm.initialize()
    await dm.close()
    print('Database initialized successfully')

asyncio.run(init_db())
"
    fi
}

# Load ML models
load_models() {
    log "Loading ML models..."
    
    cd "$PROJECT_DIR"
    
    # Check if models exist
    if [[ -f "$PROJECT_DIR/models/saved_models/delay_model.joblib" ]]; then
        info "Pre-trained models found"
    else
        warning "No pre-trained models found"
        info "Models will be initialized with default parameters"
        
        # Create placeholder model files if needed
        python3 -c "
import sys
sys.path.append('.')
from models.ml_models import ModelManager
import os

# Create models directory
os.makedirs('models/saved_models', exist_ok=True)

# Initialize model manager
mm = ModelManager()
print('Model manager initialized')
"
    fi
}

# Start API server
start_api_server() {
    log "Starting API server..."
    
    cd "$PROJECT_DIR"
    
    # Check if API server is already running
    if [[ -f "$PID_DIR/api.pid" ]]; then
        api_pid=$(cat "$PID_DIR/api.pid")
        if ps -p "$api_pid" > /dev/null 2>&1; then
            warning "API server already running (PID: $api_pid)"
            return 0
        else
            rm -f "$PID_DIR/api.pid"
        fi
    fi
    
    # Start API server with gunicorn for production
    if command -v gunicorn &> /dev/null; then
        nohup gunicorn app.main:app \
            --bind 0.0.0.0:8000 \
            --workers 4 \
            --worker-class uvicorn.workers.UvicornWorker \
            --access-logfile "$LOG_DIR/api_access.log" \
            --error-logfile "$LOG_DIR/api_error.log" \
            --pid "$PID_DIR/api.pid" \
            --daemon \
            --timeout 120 \
            --keep-alive 5 \
            --max-requests 1000 \
            --max-requests-jitter 100
        
        # Wait for server to start
        sleep 5
        
        if [[ -f "$PID_DIR/api.pid" ]]; then
            api_pid=$(cat "$PID_DIR/api.pid")
            if ps -p "$api_pid" > /dev/null 2>&1; then
                info "API server started successfully (PID: $api_pid)"
            else
                error "Failed to start API server"
                exit 1
            fi
        else
            error "API server PID file not created"
            exit 1
        fi
    else
        # Fallback to uvicorn if gunicorn is not available
        warning "Gunicorn not found, using uvicorn (not recommended for production)"
        nohup uvicorn app.main:app \
            --host 0.0.0.0 \
            --port 8000 \
            --workers 4 \
            --log-level info \
            --access-log \
            --log-config "$PROJECT_DIR/config/logging.yaml" \
            > "$LOG_DIR/api.log" 2>&1 &
        
        echo $! > "$PID_DIR/api.pid"
        info "API server started with uvicorn (PID: $(cat "$PID_DIR/api.pid"))"
    fi
}

# Start dashboard
start_dashboard() {
    log "Starting dashboard..."
    
    cd "$PROJECT_DIR"
    
    # Check if dashboard is already running
    if [[ -f "$PID_DIR/dashboard.pid" ]]; then
        dashboard_pid=$(cat "$PID_DIR/dashboard.pid")
        if ps -p "$dashboard_pid" > /dev/null 2>&1; then
            warning "Dashboard already running (PID: $dashboard_pid)"
            return 0
        else
            rm -f "$PID_DIR/dashboard.pid"
        fi
    fi
    
    # Start dashboard
    nohup streamlit run dashboard/main.py \
        --server.port 8501 \
        --server.address 0.0.0.0 \
        --server.headless true \
        --server.enableCORS false \
        --server.enableXsrfProtection true \
        --browser.gatherUsageStats false \
        --logger.level info \
        > "$LOG_DIR/dashboard.log" 2>&1 &
    
    dashboard_pid=$!
    echo $dashboard_pid > "$PID_DIR/dashboard.pid"
    
    # Wait for dashboard to start
    sleep 10
    
    if ps -p "$dashboard_pid" > /dev/null 2>&1; then
        info "Dashboard started successfully (PID: $dashboard_pid)"
    else
        error "Failed to start dashboard"
        exit 1
    fi
}

# Start monitoring service
start_monitoring() {
    log "Starting monitoring service..."
    
    cd "$PROJECT_DIR"
    
    # Check if monitoring is already running
    if [[ -f "$PID_DIR/monitoring.pid" ]]; then
        monitoring_pid=$(cat "$PID_DIR/monitoring.pid")
        if ps -p "$monitoring_pid" > /dev/null 2>&1; then
            warning "Monitoring service already running (PID: $monitoring_pid)"
            return 0
        else
            rm -f "$PID_DIR/monitoring.pid"
        fi
    fi
    
    # Start monitoring service
    nohup python3 -m app.monitoring_service \
        > "$LOG_DIR/monitoring.log" 2>&1 &
    
    monitoring_pid=$!
    echo $monitoring_pid > "$PID_DIR/monitoring.pid"
    
    # Wait for service to start
    sleep 5
    
    if ps -p "$monitoring_pid" > /dev/null 2>&1; then
        info "Monitoring service started successfully (PID: $monitoring_pid)"
    else
        warning "Failed to start monitoring service (optional)"
        rm -f "$PID_DIR/monitoring.pid"
    fi
}

# Health check
health_check() {
    log "Performing health checks..."
    
    # Check API server
    info "Checking API server..."
    if curl -s -f http://localhost:8000/health > /dev/null; then
        info "✓ API server is responding"
    else
        error "✗ API server health check failed"
        return 1
    fi
    
    # Check dashboard
    info "Checking dashboard..."
    if curl -s -f http://localhost:8501 > /dev/null; then
        info "✓ Dashboard is responding"
    else
        warning "✗ Dashboard health check failed"
    fi
    
    # Check database
    info "Checking database..."
    cd "$PROJECT_DIR"
    if python3 -c "
import asyncio
import sys
sys.path.append('.')
from app.data_manager import DataManager

async def test_db():
    try:
        dm = DataManager()
        await dm.initialize()
        trains = await dm.get_trains()
        await dm.close()
        return True
    except Exception:
        return False

result = asyncio.run(test_db())
sys.exit(0 if result else 1)
" 2>/dev/null; then
        info "✓ Database is accessible"
    else
        error "✗ Database health check failed"
        return 1
    fi
    
    return 0
}

# Display service status
show_status() {
    log "Service Status:"
    echo "=================="
    
    # API Server
    if [[ -f "$PID_DIR/api.pid" ]]; then
        api_pid=$(cat "$PID_DIR/api.pid")
        if ps -p "$api_pid" > /dev/null 2>&1; then
            echo -e "API Server:    ${GREEN}RUNNING${NC} (PID: $api_pid)"
        else
            echo -e "API Server:    ${RED}STOPPED${NC}"
        fi
    else
        echo -e "API Server:    ${RED}STOPPED${NC}"
    fi
    
    # Dashboard
    if [[ -f "$PID_DIR/dashboard.pid" ]]; then
        dashboard_pid=$(cat "$PID_DIR/dashboard.pid")
        if ps -p "$dashboard_pid" > /dev/null 2>&1; then
            echo -e "Dashboard:     ${GREEN}RUNNING${NC} (PID: $dashboard_pid)"
        else
            echo -e "Dashboard:     ${RED}STOPPED${NC}"
        fi
    else
        echo -e "Dashboard:     ${RED}STOPPED${NC}"
    fi
    
    # Monitoring
    if [[ -f "$PID_DIR/monitoring.pid" ]]; then
        monitoring_pid=$(cat "$PID_DIR/monitoring.pid")
        if ps -p "$monitoring_pid" > /dev/null 2>&1; then
            echo -e "Monitoring:    ${GREEN}RUNNING${NC} (PID: $monitoring_pid)"
        else
            echo -e "Monitoring:    ${YELLOW}STOPPED${NC}"
        fi
    else
        echo -e "Monitoring:    ${YELLOW}STOPPED${NC}"
    fi
    
    echo "=================="
    echo "Access URLs:"
    echo "- API Documentation: http://localhost:8000/docs"
    echo "- Dashboard:         http://localhost:8501"
    echo "- Health Check:      http://localhost:8000/health"
    echo "=================="
}

# Setup log rotation
setup_log_rotation() {
    log "Setting up log rotation..."
    
    # Create logrotate configuration
    cat > /tmp/train-traffic-logrotate << EOF
$LOG_DIR/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    notifempty
    copytruncate
    create 644 $(whoami) $(whoami)
}
EOF
    
    # Install logrotate configuration (requires sudo)
    if command -v sudo &> /dev/null; then
        if sudo cp /tmp/train-traffic-logrotate /etc/logrotate.d/train-traffic 2>/dev/null; then
            info "Log rotation configured"
        else
            warning "Could not install log rotation (sudo required)"
        fi
    else
        warning "Sudo not available, log rotation not configured"
    fi
    
    rm -f /tmp/train-traffic-logrotate
}

# Main execution
main() {
    log "Starting AI-Powered Train Traffic Control System in production mode..."
    
    # Change to project directory
    cd "$PROJECT_DIR"
    
    # Run startup sequence
    create_directories
    check_requirements
    activate_venv
    check_dependencies
    init_database
    load_models
    setup_log_rotation
    
    # Start services
    start_api_server
    start_dashboard
    start_monitoring
    
    # Perform health checks
    sleep 15  # Wait for all services to fully start
    
    if health_check; then
        log "All services started successfully!"
        show_status
        
        # Create startup completion marker
        echo "$(date)" > "$PROJECT_DIR/.startup_complete"
        
        info "System is ready for operation"
        info "Monitor logs with: tail -f $LOG_DIR/*.log"
        info "Stop services with: ./scripts/stop_production.sh"
        
    else
        error "Some services failed health checks"
        error "Check logs in $LOG_DIR/ for details"
        exit 1
    fi
}

# Handle script arguments
case "${1:-}" in
    "status")
        show_status
        exit 0
        ;;
    "health")
        activate_venv
        health_check
        exit $?
        ;;
    "")
        main
        ;;
    *)
        echo "Usage: $0 [status|health]"
        echo "  status  - Show service status"
        echo "  health  - Perform health checks"
        echo "  (no args) - Start all services"
        exit 1
        ;;
esac