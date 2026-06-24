# PHTN.AI Super-Agent Framework - Management Scripts

This directory contains shell scripts for managing the PHTN.AI Super-Agent Framework.

## 📋 Available Scripts

### 🚀 `start.sh` - Start the Super-Agent

Starts the super-agent framework server in the background.

```bash
./scripts/start.sh
```

**Features:**
- ✅ Pre-flight checks (port availability, configuration file)
- ✅ Starts server in background with nohup
- ✅ Saves PID to `.super-agent.pid`
- ✅ Logs output to `logs/super-agent.log`
- ✅ Displays orchestration configuration
- ✅ Shows quick command reference

**Output:**
- Server URL: http://localhost:7000
- PID file: `.super-agent.pid`
- Log file: `logs/super-agent.log`

---

### 🛑 `stop.sh` - Stop the Super-Agent

Gracefully stops the running super-agent server.

```bash
./scripts/stop.sh
```

**Features:**
- ✅ Graceful shutdown (SIGTERM)
- ✅ Force kill after 10 seconds if needed
- ✅ Cleans up PID file
- ✅ Handles stale PID files
- ✅ Can stop by port if PID file missing

**Exit Codes:**
- 0: Successfully stopped
- 1: Failed to stop

---

### 📊 `status.sh` - Check Server Status

Displays the current status of the super-agent server.

```bash
./scripts/status.sh
```

**Information Displayed:**
- ✅ Running status (RUNNING/NOT RUNNING)
- ✅ Process ID (PID)
- ✅ CPU and memory usage
- ✅ Start time
- ✅ Server URL and port
- ✅ API health check
- ✅ Orchestration configuration
- ✅ Sub-agents count
- ✅ Workflow structure
- ✅ File locations and sizes

**Exit Codes:**
- 0: Server is running
- 1: Server is not running

---

### 🔄 `restart.sh` - Restart the Super-Agent

Stops and then starts the super-agent server.

```bash
./scripts/restart.sh
```

**Features:**
- ✅ Calls `stop.sh` followed by `start.sh`
- ✅ Waits 2 seconds between stop and start
- ✅ Useful for applying configuration changes

---

## 🎯 Common Usage Patterns

### Start the Server
```bash
cd /path/to/framework
./scripts/start.sh
```

### Check if Running
```bash
./scripts/status.sh
```

### View Logs in Real-Time
```bash
tail -f logs/super-agent.log
```

### Stop the Server
```bash
./scripts/stop.sh
```

### Restart After Config Changes
```bash
./scripts/restart.sh
```

### Quick Test
```bash
# Start
./scripts/start.sh

# Check status
./scripts/status.sh

# Test API
curl http://localhost:7000/api/orchestration/config | python3 -m json.tool

# Stop
./scripts/stop.sh
```

---

## 📁 Generated Files

The scripts create and manage the following files:

| File | Purpose | Location |
|------|---------|----------|
| `.super-agent.pid` | Process ID of running server | Framework root |
| `logs/super-agent.log` | Server output and logs | `logs/` directory |

---

## 🔧 Configuration

The scripts use the following default configuration:

- **Port**: 7000 (from `config.py`)
- **Host**: 0.0.0.0 (listens on all interfaces)
- **Log Directory**: `logs/`
- **PID File**: `.super-agent.pid`
- **Schema File**: `.phtnai/PHTNAI_ORCHESTRATION.json`

To change the port, edit `config.py`:
```python
SERVICE_PORT = 7000  # Change to your desired port
```

---

## 🐛 Troubleshooting

### Port Already in Use
```bash
# Find process using port 7000
lsof -ti:7000

# Kill the process
kill -9 $(lsof -ti:7000)

# Or use the stop script
./scripts/stop.sh
```

### Stale PID File
```bash
# Remove stale PID file
rm -f .super-agent.pid

# Or let stop.sh handle it
./scripts/stop.sh
```

### Server Won't Start
```bash
# Check configuration
ls -la .phtnai/PHTNAI_ORCHESTRATION.json

# Check logs
cat logs/super-agent.log

# Verify Python dependencies
pip3 list | grep -E "fastapi|uvicorn|langgraph|pydantic"
```

### Server Not Responding
```bash
# Check if process is running
./scripts/status.sh

# Check logs for errors
tail -50 logs/super-agent.log

# Restart the server
./scripts/restart.sh
```

---

## 🔒 Permissions

The scripts require execute permissions. If you get a "Permission denied" error:

```bash
chmod +x scripts/*.sh
```

---

## 🌐 Network Access

By default, the server listens on `0.0.0.0:7000`, making it accessible from:
- **Localhost**: http://localhost:7000
- **Local Network**: http://<your-ip>:7000

To restrict to localhost only, modify `start.sh`:
```bash
# Change this line:
nohup python3 -m uvicorn app:app --host 0.0.0.0 --port $PORT > "$LOG_FILE" 2>&1 &

# To this:
nohup python3 -m uvicorn app:app --host 127.0.0.1 --port $PORT > "$LOG_FILE" 2>&1 &
```

---

## 📊 Monitoring

### Real-Time Logs
```bash
tail -f logs/super-agent.log
```

### Server Status
```bash
watch -n 5 './scripts/status.sh'
```

### API Health Check
```bash
curl -s http://localhost:7000/api/orchestration/config | python3 -m json.tool
```

### Process Monitoring
```bash
ps aux | grep "uvicorn app:app"
```

---

## 🚀 Production Deployment

For production, consider:

1. **Use a Virtual Environment**
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Use a Process Manager** (systemd, supervisor, PM2)
   ```bash
   # Example systemd service
   sudo systemctl start phtn-super-agent
   sudo systemctl enable phtn-super-agent
   ```

3. **Set Up Log Rotation**
   ```bash
   # /etc/logrotate.d/phtn-super-agent
   /path/to/logs/super-agent.log {
       daily
       rotate 7
       compress
       missingok
       notifempty
   }
   ```

4. **Configure Monitoring** (Prometheus, Grafana, ELK)

5. **Use Helm Charts** (see `phtnai-iac-framework/helm-charts`)

---

## 📚 Related Documentation

- **Deployment Guide**: `../DEPLOYMENT_SUCCESS.md`
- **Quick Reference**: `../QUICK_REFERENCE.md`
- **Configuration Guide**: `../CONFIGURATION_LAYERS_GUIDE.md`
- **Migration Guide**: `../MIGRATION_GUIDE.md`

---

## 🤝 Contributing

To add new management scripts:

1. Create a new `.sh` file in this directory
2. Add execute permissions: `chmod +x scripts/your-script.sh`
3. Follow the existing script structure (colors, error handling)
4. Update this README with documentation

---

**Happy Orchestrating! 🎊**

