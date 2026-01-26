#!/usr/bin/env python
import os
import sys
import time
import subprocess
import webbrowser
import platform
import shutil
import argparse
import json
import psutil
import signal
import asyncio

def check_dependencies():
    """Check if required dependencies are installed and install them if needed."""
    print("Checking dependencies...")
    
    # Check if pip is available
    try:
        subprocess.run([sys.executable, "-m", "pip", "--version"], 
                      check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except subprocess.CalledProcessError:
        print("Error: pip is not installed. Please install pip first.")
        sys.exit(1)
    
    # Find the requirements.txt file - check multiple possible locations
    requirements_paths = [
        "requirements.txt",                    # Current directory (development mode)
        "resources/requirements.txt",          # In resources subdirectory (packaged app)
        "../requirements.txt",                 # Parent directory
        os.path.join(os.path.dirname(__file__), "requirements.txt"),  # Same directory as script
        os.path.join(os.path.dirname(__file__), "resources", "requirements.txt")  # Resources subdir relative to script
    ]
    
    requirements_file = None
    for path in requirements_paths:
        if os.path.exists(path):
            requirements_file = path
            print(f"Found requirements.txt at: {path}")
            break
    
    if not requirements_file:
        print("Warning: requirements.txt not found. Attempting to continue without installing dependencies...")
        print("If you encounter import errors, please install dependencies manually.")
        return
    
    # Install required packages
    print("Installing required packages...")
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "-r", requirements_file], check=True)
        print("Dependencies installed successfully.")
    except subprocess.CalledProcessError:
        print("Error installing dependencies. Please check your requirements.txt file.")
        sys.exit(1)

def check_docker():
    """Check if Docker and Docker Compose are installed."""
    print("Checking Docker installation...")
    
    try:
        # Check Docker
        docker_result = subprocess.run(["docker", "--version"], 
                                     check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        print(f"Docker: {docker_result.stdout.decode().strip()}")
        
        # Check Docker Compose
        compose_cmd = ["docker", "compose", "version"]
        if platform.system() == "Windows" and platform.release() in ("7", "8", "8.1"):
            # For older Windows versions, docker-compose might be separate
            compose_cmd = ["docker-compose", "--version"]
            
        compose_result = subprocess.run(compose_cmd, 
                                      check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        print(f"Docker Compose: {compose_result.stdout.decode().strip()}")
        
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("Docker or Docker Compose not found.")
        print("Please install Docker Desktop from https://www.docker.com/products/docker-desktop")
        return False

def ensure_directories():
    """Create necessary directories if they don't exist."""
    print("Setting up directories...")
    
    # Find the working directory for configs (prefer resources directory if it exists)
    config_base_dir = "."
    if os.path.exists("resources"):
        config_base_dir = "resources"
    elif os.path.exists(os.path.join(os.path.dirname(__file__), "resources")):
        config_base_dir = os.path.join(os.path.dirname(__file__), "resources")
    
    # Ensure prometheus directory exists
    prometheus_dir = os.path.join(config_base_dir, "prometheus")
    os.makedirs(prometheus_dir, exist_ok=True)
    
    # Ensure grafana directory and subdirectories exist
    grafana_datasources_dir = os.path.join(config_base_dir, "grafana", "provisioning", "datasources")
    grafana_dashboards_dir = os.path.join(config_base_dir, "grafana", "provisioning", "dashboards")
    os.makedirs(grafana_datasources_dir, exist_ok=True)
    os.makedirs(grafana_dashboards_dir, exist_ok=True)
    
    print("Directories set up successfully.")

def find_resource_file(filename):
    """Find a resource file in multiple possible locations."""
    search_paths = [
        filename,                                                    # Current directory
        f"resources/{filename}",                                     # Resources subdirectory
        os.path.join(os.path.dirname(__file__), filename),          # Same directory as script
        os.path.join(os.path.dirname(__file__), "resources", filename),  # Resources subdir relative to script
        f"../{filename}",                                           # Parent directory
    ]
    
    for path in search_paths:
        if os.path.exists(path):
            print(f"Found {filename} at: {path}")
            return path
    
    return None

def check_config_files():
    """Check if configuration files exist, create them if not."""
    print("Checking configuration files...")
    
    # Find the working directory for configs (prefer resources directory if it exists)
    config_base_dir = "."
    if os.path.exists("resources"):
        config_base_dir = "resources"
    elif os.path.exists(os.path.join(os.path.dirname(__file__), "resources")):
        config_base_dir = os.path.join(os.path.dirname(__file__), "resources")
    
    # Check prometheus config
    prometheus_config_path = os.path.join(config_base_dir, "prometheus", "prometheus.yml")
    if not os.path.exists(prometheus_config_path):
        print("Creating prometheus.yml...")
        os.makedirs(os.path.dirname(prometheus_config_path), exist_ok=True)
        # This file contains the Prometheus configuration
        prometheus_config = """global:
  scrape_interval: 15s
  evaluation_interval: 15s

alerting:
  alertmanagers:
    - static_configs:
        - targets:
          # - alertmanager:9093

rule_files:
  # - "first_rules.yml"
  # - "second_rules.yml"

scrape_configs:
  - job_name: "prometheus"
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: "firehose"
    scrape_interval: 5s
    static_configs:
      - targets: ["host.docker.internal:9090"]  # For Windows Docker
      # - targets: ["172.17.0.1:9090"]  # For Linux Docker
      # - targets: ["localhost:9090"]  # For direct host access

    # Allow metrics endpoint without TLS
    scheme: http
"""
        with open(prometheus_config_path, "w") as f:
            f.write(prometheus_config)
    
    # Check Grafana datasource config
    grafana_datasource_path = os.path.join(config_base_dir, "grafana", "provisioning", "datasources", "prometheus.yml")
    if not os.path.exists(grafana_datasource_path):
        print("Creating Grafana datasource configuration...")
        os.makedirs(os.path.dirname(grafana_datasource_path), exist_ok=True)
        datasource_config = """apiVersion: 1

datasources:
  - name: Prometheus
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
"""
        with open(grafana_datasource_path, "w") as f:
            f.write(datasource_config)
    
    # Check Grafana dashboard config
    grafana_dashboard_config_path = os.path.join(config_base_dir, "grafana", "provisioning", "dashboards", "dashboard.yml")
    if not os.path.exists(grafana_dashboard_config_path):
        print("Creating Grafana dashboard configuration...")
        os.makedirs(os.path.dirname(grafana_dashboard_config_path), exist_ok=True)
        dashboard_config = """apiVersion: 1

providers:
  - name: 'Default'
    orgId: 1
    folder: ''
    type: file
    disableDeletion: false
    editable: true
    options:
      path: /etc/grafana/provisioning/dashboards
"""
        with open(grafana_dashboard_config_path, "w") as f:
            f.write(dashboard_config)
    
    # Check if we have the dashboard JSON file
    grafana_dashboard_json_path = os.path.join(config_base_dir, "grafana", "provisioning", "dashboards", "firehose-dashboard.json")
    if not os.path.exists(grafana_dashboard_json_path):
        print("Creating Grafana dashboard JSON...")
        # Check if it exists in the source location first
        source_dashboard = find_resource_file("grafana/provisioning/dashboards/firehose-dashboard.json")
        if source_dashboard:
            os.makedirs(os.path.dirname(grafana_dashboard_json_path), exist_ok=True)
            shutil.copy(source_dashboard, grafana_dashboard_json_path)
        else:
            print("Warning: Dashboard JSON file not found.")
            print("The basic dashboard will be available, but you'll need to import the dashboard.")
    
    # Check if docker-compose.yml exists
    docker_compose_file = find_resource_file("docker-compose.yml")
    if not docker_compose_file:
        docker_compose_path = os.path.join(config_base_dir, "docker-compose.yml")
        print(f"Creating docker-compose.yml at {docker_compose_path}...")
        
        # Ensure the directory exists
        os.makedirs(os.path.dirname(docker_compose_path) if os.path.dirname(docker_compose_path) else ".", exist_ok=True)
        
        docker_compose = """version: '3.8'

services:
  prometheus:
    image: prom/prometheus:latest
    container_name: prometheus
    ports:
      - "9090:9090"
    volumes:
      - ./prometheus:/etc/prometheus
      - prometheus_data:/prometheus
    command:
      - '--config.file=/etc/prometheus/prometheus.yml'
      - '--storage.tsdb.path=/prometheus'
      - '--web.console.libraries=/etc/prometheus/console_libraries'
      - '--web.console.templates=/etc/prometheus/consoles'
      - '--web.enable-lifecycle'
    restart: unless-stopped
    networks:
      - monitoring

  grafana:
    image: grafana/grafana:latest
    container_name: grafana
    ports:
      - "3000:3000"
    volumes:
      - grafana_data:/var/lib/grafana
      - ./grafana/provisioning:/etc/grafana/provisioning
    environment:
      - GF_SECURITY_ADMIN_USER=admin
      - GF_SECURITY_ADMIN_PASSWORD=admin
      - GF_USERS_ALLOW_SIGN_UP=false
    restart: unless-stopped
    networks:
      - monitoring
    depends_on:
      - prometheus

networks:
  monitoring:
    driver: bridge

volumes:
  prometheus_data:
  grafana_data:
"""
        with open(docker_compose_path, "w") as f:
            f.write(docker_compose)
    
    print("Configuration files checked and created if needed.")

def send_to_electron(data):
    """Send a JSON-formatted message to the Electron main process."""
    try:
        message = json.dumps(data)
        print(f"TO_ELECTRON:{message}", flush=True)
    except TypeError as e:
        # Fallback for non-serializable data
        error_message = json.dumps({'status': 'ERROR', 'message': f"Serialization error: {e}"})
        print(f"TO_ELECTRON:{error_message}", flush=True)

def start_docker_services():
    """Start Docker Compose services."""
    print("Starting Docker services (Prometheus and Grafana)...")
    
    # Find docker-compose.yml file
    docker_compose_file = find_resource_file("docker-compose.yml")
    if not docker_compose_file:
        print("Error: docker-compose.yml not found!")
        return False
    
    # Change to the directory containing docker-compose.yml
    compose_dir = os.path.dirname(docker_compose_file) or "."
    original_cwd = os.getcwd()
    
    try:
        os.chdir(compose_dir)
        print(f"Changed working directory to: {os.getcwd()}")
        
        # Use the basename of the file since we're in the correct directory
        compose_filename = os.path.basename(docker_compose_file)
        
        # Stop any running containers from a previous session to avoid conflicts
        print("Stopping existing containers...")
        subprocess.run(["docker", "compose", "-f", compose_filename, "down"], check=False)

        # Pull images first to ensure we have the latest versions
        subprocess.run(["docker", "compose", "-f", compose_filename, "pull"], check=True)
        
        # Start services in detached mode
        subprocess.run(["docker", "compose", "-f", compose_filename, "up", "-d"], check=True)
        print("Docker services started successfully.")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error starting Docker services: {e}")
        return False
    finally:
        # Always return to the original directory
        os.chdir(original_cwd)

def is_port_in_use(port):
    """Check if a port is in use.
    
    First tries using psutil (which requires elevated permissions),
    then falls back to a socket connection attempt method if that fails.
    """
    try:
        # Try the psutil method first (this might fail due to permissions)
        for conn in psutil.net_connections():
            if conn.laddr.port == port:
                return True
        return False
    except (psutil.AccessDenied, PermissionError) as e:
        # Fall back to socket method if we hit permission issues
        print(f"Permission issue with psutil.net_connections(): {e}")
        print("Falling back to socket-based port check...")
        import socket
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                # Try to bind to the port - if it succeeds, the port is free
                s.bind(("127.0.0.1", port))
                # Port is free
                return False
            except socket.error:
                # Port is in use
                return True

def start_firehose_service(dry_run=False):
    """Start the Firehose service."""
    print("Starting Firehose service...")
    
    # Check if ports are already in use
    if is_port_in_use(9090):
        print("Warning: Port 9090 is already in use. The metrics server might fail to start.")
    
    # Import the main module and start the service
    try:
        from functions.firehose.main import main
        import asyncio
        
        # If dry-run is enabled, inject the flag into sys.argv for the firehose module
        if dry_run:
            if '--dry-run' not in sys.argv:
                sys.argv.append('--dry-run')
            print("🔧 Dry-run mode enabled: Firehose will run without OneSignal")
        
        # Create a new event loop for the firehose process
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        # Start the firehose service in a task
        firehose_task = loop.create_task(main())
        
        print("Firehose service started successfully.")
        return firehose_task, loop
    except ImportError as e:
        print(f"Error importing firehose service: {e}")
        print("Make sure the service is correctly installed in the functions/firehose directory.")
        return None, None
    except Exception as e:
        print(f"Error starting firehose service: {e}")
        return None, None

def open_dashboard(is_electron_mode=False):
    """Open the Grafana dashboard in a web browser."""
    grafana_url = "http://localhost:3000"
    max_attempts = 30
    attempt = 0
    
    print("Waiting for Grafana dashboard to be ready...")
    
    # Define a function to send messages to Electron if in electron mode
    def notify_electron(status, message=None):
        if is_electron_mode:
            payload = {'status': status}
            if message:
                payload['message'] = message
            send_to_electron(payload)

    while attempt < max_attempts:
        try:
            import requests
            response = requests.get(grafana_url)
            if response.status_code == 200:
                print("Grafana dashboard is ready!")
                
                # Notify Electron that services are ready
                notify_electron("SERVICES_READY")
                
                if not is_electron_mode:
                    # Only open browser automatically in standalone mode
                    print(f"Opening dashboard at {grafana_url}")
                    webbrowser.open(grafana_url)
                return True
        except Exception as e:
            print(f"Dashboard not yet ready: {e}")
        
        attempt += 1
        time.sleep(1)
    
    print(f"WARNING: Could not connect to Grafana at {grafana_url} after {max_attempts} attempts")
    notify_electron("ERROR", f"Could not connect to Grafana at {grafana_url}")
    return False

def handle_shutdown(firehose_task, loop, is_electron_mode=False):
    """Handle graceful shutdown of services."""
    print("\nShutting down services...")
    
    if firehose_task and not firehose_task.done():
        firehose_task.cancel()
        
        # Wait for the task to be cancelled.
        # NOTE: Do NOT close the loop here - it must only be closed after
        # run_forever/run_until_complete returns to avoid race conditions.
        try:
            # If the loop is not running, we can run_until_complete to ensure cancellation
            if loop and not loop.is_running():
                loop.run_until_complete(firehose_task)
        except asyncio.CancelledError:
            pass
    
    # Stop Docker services
    if not is_electron_mode:  # In Electron mode, we let the main process handle cleanup
        print("Stopping Docker services...")
        try:
            subprocess.run(["docker", "compose", "down"], check=True)
            print("Docker services stopped.")
        except subprocess.CalledProcessError as e:
            print(f"Error stopping Docker services: {e}")
    
    print("Shutdown complete.")

def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description='Start the Bluesky Firehose Notification Service with metrics.')
    parser.add_argument('--electron-mode', action='store_true', help='Run in Electron app mode')
    parser.add_argument('--verbose', '-v', action='store_true', help='Enable verbose output')
    parser.add_argument('--dry-run', action='store_true', help='Run firehose in dry-run mode (no OneSignal required)')
    return parser.parse_args()

def main():
    """Main function to orchestrate the startup process."""
    args = parse_arguments()
    is_electron_mode = args.electron_mode
    
    if is_electron_mode:
        print("Running in Electron mode")
        send_to_electron({'status': 'PYTHON_STARTED'})
    else:
        print("Running in standalone mode")
    
    # In Electron mode (packaged apps), attempting to run pip installs at runtime is
    # often undesirable (may be offline and/or the app bundle can be read-only).
    # We expect dependencies to be preinstalled into the bundled Python runtime.
    if not is_electron_mode:
        check_dependencies()
    else:
        print("Skipping runtime dependency installation in Electron mode")
    
    # Check if Docker is installed
    if not check_docker():
        sys.exit(1)
    
    # Set up directories and config files
    ensure_directories()
    check_config_files()
    
    # Start Docker services
    if not start_docker_services():
        sys.exit(1)
    
    # Start firehose service
    firehose_task, loop = start_firehose_service(dry_run=args.dry_run)
    if not firehose_task or not loop:
        sys.exit(1)
    
    # Wait a bit for services to start
    time.sleep(2)
    
    # Open the dashboard in browser
    open_dashboard(is_electron_mode)
    
    # Set up signal handlers for graceful shutdown
    def signal_handler(sig, frame):
        print("\nReceived interrupt signal. Shutting down...")
        if loop:
            # Schedule the loop to stop. The loop.close() will happen in the
            # finally block after run_forever() returns to avoid race conditions.
            loop.call_soon_threadsafe(loop.stop)
    
    signal.signal(signal.SIGINT, signal_handler)
    
    if not is_electron_mode:
        print("\nPress Ctrl+C to quit.")
        
        # Keep the script running
        try:
            # Run the event loop
            loop.run_forever()
        except KeyboardInterrupt:
            pass
        finally:
            # Ensure shutdown happens (cancels tasks, stops Docker if needed)
            handle_shutdown(firehose_task, loop, is_electron_mode)
            
            # Close the loop ONLY after run_forever() has returned.
            # This prevents the race condition where loop.stop() is scheduled
            # but loop.close() is called before the stop completes.
            if loop and not loop.is_closed():
                loop.close()
                print("Event loop closed.")
    else:
        # In Electron mode, we need to communicate status back to the main process
        print("Services started. Running in Electron mode.")
        
        # Check if Grafana is ready and notify Electron
        import urllib.request
        import urllib.error
        
        max_retries = 30
        retry_delay = 2
        
        for retry in range(max_retries):
            try:
                urllib.request.urlopen("http://localhost:3000")
                print("Grafana dashboard is ready", flush=True)
                sys.stdout.flush()
                break
            except urllib.error.URLError:
                print(f"Waiting for Grafana to start ({retry+1}/{max_retries})...", flush=True)
                time.sleep(retry_delay)
        
        # Run the event loop to keep the service running
        try:
            loop.run_forever()
        except KeyboardInterrupt:
            pass
        except Exception as e:
            print(f"Error in Electron mode: {e}")
        finally:
            # Ensure shutdown happens (cancels tasks, stops Docker if needed)
            handle_shutdown(firehose_task, loop, is_electron_mode)
            
            # Close the loop ONLY after run_forever() has returned.
            # This prevents the race condition where loop.stop() is scheduled
            # but loop.close() is called before the stop completes.
            if loop and not loop.is_closed():
                loop.close()
                print("Event loop closed.")

if __name__ == "__main__":
    main() 