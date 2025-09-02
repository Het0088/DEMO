# Installation Guide

## AI-Powered Train Traffic Control System (SIH25022)

This guide will help you set up and deploy the AI-powered train traffic control system for maximizing section throughput.

## System Requirements

### Hardware Requirements

**Minimum Requirements:**
- CPU: 4 cores, 2.5 GHz
- RAM: 8 GB
- Storage: 50 GB SSD
- Network: 1 Gbps Ethernet

**Recommended Requirements:**
- CPU: 8 cores, 3.0 GHz or higher
- RAM: 16 GB or more
- Storage: 100 GB NVMe SSD
- Network: 10 Gbps Ethernet
- GPU: Optional, for enhanced ML performance

### Software Requirements

**Operating System:**
- Linux (Ubuntu 20.04 LTS or later) - Recommended
- Windows 10/11 (for development)
- macOS 11.0 or later (for development)

**Python Environment:**
- Python 3.9 or later
- pip package manager
- Virtual environment support

**Database:**
- SQLite (included) - for development
- PostgreSQL 13+ (recommended for production)
- Redis (optional, for caching)

**Additional Tools:**
- Docker (optional, for containerized deployment)
- Git (for version control)
- Node.js 16+ (for frontend development, if needed)

## Installation Steps

### 1. Clone the Repository

```bash
git clone https://github.com/your-org/ai-train-traffic-control.git
cd ai-train-traffic-control
```

### 2. Set Up Python Environment

#### Using Virtual Environment (Recommended)

```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Linux/macOS:
source venv/bin/activate
# On Windows:
venv\Scripts\activate

# Upgrade pip
pip install --upgrade pip
```

#### Using Conda (Alternative)

```bash
# Create conda environment
conda create -n train-traffic python=3.9
conda activate train-traffic
```

### 3. Install Dependencies

```bash
# Install Python packages
pip install -r requirements.txt

# Install additional system packages (Ubuntu/Debian)
sudo apt-get update
sudo apt-get install -y build-essential libpq-dev python3-dev

# For CentOS/RHEL
sudo yum groupinstall -y "Development Tools"
sudo yum install -y postgresql-devel python3-devel
```

### 4. Database Setup

#### SQLite (Development)

SQLite database will be created automatically when you first run the application.

#### PostgreSQL (Production)

```bash
# Install PostgreSQL
sudo apt-get install postgresql postgresql-contrib

# Create database and user
sudo -u postgres psql

CREATE DATABASE train_traffic_control;
CREATE USER train_controller WITH PASSWORD 'your_secure_password';
GRANT ALL PRIVILEGES ON DATABASE train_traffic_control TO train_controller;
\q
```

Update the database configuration in `config/database.py`:

```python
DATABASE_URL = "postgresql://train_controller:your_secure_password@localhost/train_traffic_control"
```

### 5. Configuration

#### Environment Variables

Create a `.env` file in the project root:

```bash
# Application settings
DEBUG=False
SECRET_KEY=your_very_secure_secret_key_here
API_HOST=0.0.0.0
API_PORT=8000
DASHBOARD_PORT=8501

# Database settings
DATABASE_URL=sqlite:///data/traffic_control.db
# For PostgreSQL: postgresql://user:password@localhost/dbname

# Redis settings (optional)
REDIS_URL=redis://localhost:6379/0

# External system integrations
TMS_API_URL=http://tms.railway.gov.in
TMS_API_KEY=your_tms_api_key
SIGNALING_API_URL=http://signaling.railway.gov.in
WEATHER_API_KEY=your_weather_api_key

# Logging
LOG_LEVEL=INFO
LOG_FILE=logs/train_traffic.log

# Security
JWT_SECRET_KEY=your_jwt_secret_key
CORS_ORIGINS=http://localhost:8501,https://your-domain.com
```

#### Application Configuration

Edit `config/settings.py` for application-specific settings:

```python
# Business rules
SAFETY_BUFFER_MINUTES = 3
MAX_HOLDING_TIME_MINUTES = 30
OPTIMIZATION_TIME_LIMIT_SECONDS = 30

# ML model settings
MODEL_RETRAIN_INTERVAL_HOURS = 24
PREDICTION_CONFIDENCE_THRESHOLD = 0.7

# Monitoring settings
METRICS_RETENTION_DAYS = 30
ALERT_EMAIL_ENABLED = True
ALERT_RECIPIENTS = ["controller@railway.gov.in"]
```

### 6. Initialize Database

```bash
# Run database migrations
python -m app.database.init_db

# Create initial data (optional)
python -m app.database.seed_data
```

### 7. Train ML Models (Optional)

```bash
# Train models with sample data
python -m models.train_models --data-path data/training/

# Or use pre-trained models (if available)
mkdir -p models/saved_models/
# Copy pre-trained model files to models/saved_models/
```

### 8. Test Installation

```bash
# Run unit tests
python -m pytest tests/

# Run integration tests
python -m pytest tests/integration/

# Test API endpoints
python -m tests.test_api
```

### 9. Start the System

#### Development Mode

```bash
# Terminal 1: Start API server
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Terminal 2: Start dashboard
streamlit run dashboard/main.py --server.port 8501

# Terminal 3: Start monitoring (optional)
python -m app.monitoring_service
```

#### Production Mode

```bash
# Start all services
./scripts/start_production.sh

# Or use process manager
pm2 start ecosystem.config.js
```

## Docker Deployment

### Using Docker Compose (Recommended)

```bash
# Build and start services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

### Manual Docker Setup

```bash
# Build image
docker build -t train-traffic-control .

# Run container
docker run -d \
  --name train-traffic-api \
  -p 8000:8000 \
  -v $(pwd)/data:/app/data \
  -e DATABASE_URL=sqlite:///app/data/traffic_control.db \
  train-traffic-control

# Run dashboard
docker run -d \
  --name train-traffic-dashboard \
  -p 8501:8501 \
  --link train-traffic-api:api \
  train-traffic-control \
  streamlit run dashboard/main.py --server.port 8501
```

## Production Deployment

### 1. Security Hardening

```bash
# Set secure file permissions
chmod 600 .env
chmod 700 data/
chmod 700 logs/

# Configure firewall
sudo ufw allow 22/tcp
sudo ufw allow 8000/tcp
sudo ufw allow 8501/tcp
sudo ufw enable
```

### 2. SSL/TLS Configuration

```bash
# Install SSL certificate (Let's Encrypt example)
sudo apt-get install certbot python3-certbot-nginx

# Configure nginx reverse proxy
sudo cp configs/nginx/train-traffic.conf /etc/nginx/sites-available/
sudo ln -s /etc/nginx/sites-available/train-traffic.conf /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

### 3. Process Management

```bash
# Install PM2
npm install -g pm2

# Start services with PM2
pm2 start ecosystem.config.js

# Set up auto-restart
pm2 startup
pm2 save
```

### 4. Monitoring Setup

```bash
# Install system monitoring
sudo apt-get install htop iotop nethogs

# Configure log rotation
sudo cp configs/logrotate/train-traffic /etc/logrotate.d/

# Set up health checks
sudo cp scripts/healthcheck.sh /usr/local/bin/
sudo chmod +x /usr/local/bin/healthcheck.sh

# Add to crontab
echo "*/5 * * * * /usr/local/bin/healthcheck.sh" | sudo crontab -
```

## Verification

### 1. Health Checks

```bash
# Check API health
curl http://localhost:8000/health

# Check dashboard access
curl http://localhost:8501

# Check database connection
python -c "from app.data_manager import DataManager; import asyncio; asyncio.run(DataManager().initialize())"
```

### 2. System Status

```bash
# Check running processes
ps aux | grep -E "(uvicorn|streamlit)"

# Check ports
netstat -tlnp | grep -E "(8000|8501)"

# Check logs
tail -f logs/train_traffic.log
```

### 3. Performance Test

```bash
# Run performance tests
python -m tests.performance_test

# Load test API
ab -n 1000 -c 10 http://localhost:8000/trains

# Monitor system resources
htop
```

## Troubleshooting

### Common Issues

1. **Port Already in Use**
   ```bash
   # Find and kill process using port
   sudo lsof -i :8000
   sudo kill -9 <PID>
   ```

2. **Database Connection Error**
   ```bash
   # Check database status
   sudo systemctl status postgresql
   
   # Reset database
   python -m app.database.reset_db
   ```

3. **Permission Denied**
   ```bash
   # Fix file permissions
   sudo chown -R $USER:$USER .
   chmod +x scripts/*.sh
   ```

4. **Memory Issues**
   ```bash
   # Check memory usage
   free -h
   
   # Increase swap space
   sudo fallocate -l 4G /swapfile
   sudo chmod 600 /swapfile
   sudo mkswap /swapfile
   sudo swapon /swapfile
   ```

### Log Analysis

```bash
# View API logs
tail -f logs/api.log

# View error logs
grep -i error logs/train_traffic.log

# View performance logs
grep -i "slow\|timeout" logs/train_traffic.log
```

### Getting Help

1. Check the [FAQ](FAQ.md)
2. Review [API Documentation](API.md)
3. Submit issues on GitHub
4. Contact support: support@railway.gov.in

## Next Steps

1. Read the [User Guide](USER_GUIDE.md)
2. Review [API Documentation](API.md)
3. Configure [External Integrations](INTEGRATIONS.md)
4. Set up [Monitoring and Alerts](MONITORING.md)
5. Review [Security Guidelines](SECURITY.md)

## Updates and Maintenance

```bash
# Update system
git pull origin main
pip install -r requirements.txt --upgrade

# Restart services
./scripts/restart_services.sh

# Backup data
./scripts/backup_data.sh
```