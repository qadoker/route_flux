#!/usr/bin/env python3
"""
RouteFlux Development Server Runner
Starts the FastAPI backend and serves the frontend.
"""

import subprocess
import sys
import os
import signal
from pathlib import Path

# Get project root
PROJECT_ROOT = Path(__file__).parent
DEFAULT_PORT = 8000


def check_dependencies():
    """Check if required dependencies are installed"""
    try:
        import fastapi
        import uvicorn
        import gpxpy
        import moviepy
        import staticmap
        print("✅ All required dependencies are installed")
        return True
    except ImportError as e:
        print(f"❌ Missing dependency: {e.name}")
        print("\nInstall dependencies with:")
        print("  pip install -r requirements.txt")
        return False


def get_pid_on_port(port: int) -> list[int]:
    """Get PIDs of processes using the specified port"""
    pids = []
    try:
        # Use lsof to find processes on the port
        result = subprocess.run(
            ["lsof", "-t", f"-i:{port}"],
            capture_output=True,
            text=True
        )
        if result.returncode == 0 and result.stdout.strip():
            pids = [int(pid) for pid in result.stdout.strip().split('\n') if pid]
    except Exception as e:
        print(f"⚠️ Could not check port: {e}")
    return pids


def kill_process_on_port(port: int) -> bool:
    """Kill any process using the specified port"""
    pids = get_pid_on_port(port)
    
    if not pids:
        return True
    
    print(f"🔍 Found {len(pids)} process(es) on port {port}: {pids}")
    
    for pid in pids:
        try:
            os.kill(pid, signal.SIGTERM)
            print(f"   ✅ Killed process {pid}")
        except ProcessLookupError:
            print(f"   ⚠️ Process {pid} already terminated")
        except PermissionError:
            print(f"   ❌ Permission denied to kill {pid}")
            return False
    
    # Wait a moment for processes to terminate
    import time
    time.sleep(1)
    
    # Check if port is now free
    remaining = get_pid_on_port(port)
    if remaining:
        print(f"   ⚠️ Force killing remaining processes...")
        for pid in remaining:
            try:
                os.kill(pid, signal.SIGKILL)
            except:
                pass
        time.sleep(0.5)
    
    return True


def kill_server(port: int = DEFAULT_PORT):
    """Kill any RouteFlux server running on the port"""
    print(f"\n🛑 Stopping RouteFlux server on port {port}...")
    
    pids = get_pid_on_port(port)
    
    if not pids:
        print("   No server running on this port.")
        return
    
    if kill_process_on_port(port):
        print("   ✅ Server stopped successfully")
    else:
        print("   ❌ Failed to stop server")


def run_server(port: int = DEFAULT_PORT, auto_kill: bool = True):
    """Run the FastAPI server"""
    if not check_dependencies():
        sys.exit(1)
    
    # Check if port is in use and kill if needed
    if auto_kill:
        pids = get_pid_on_port(port)
        if pids:
            print(f"\n⚠️ Port {port} is already in use!")
            kill_process_on_port(port)
    
    print("\n" + "="*50)
    print("🚀 Starting RouteFlux Server")
    print("="*50)
    print(f"\n📍 API:      http://localhost:{port}")
    print(f"📚 Docs:     http://localhost:{port}/docs")
    print(f"🌐 Frontend: http://localhost:{port}/app/")
    print("\nPress Ctrl+C to stop\n")
    
    # Change to project root
    os.chdir(PROJECT_ROOT)
    
    # Run uvicorn
    subprocess.run([
        sys.executable, "-m", "uvicorn",
        "backend.main:app",
        "--reload",
        "--host", "0.0.0.0",
        "--port", str(port)
    ])


def main():
    """Main entry point with CLI arguments"""
    import argparse
    
    parser = argparse.ArgumentParser(description="RouteFlux Server Manager")
    parser.add_argument(
        "command",
        nargs="?",
        default="run",
        choices=["run", "kill", "restart"],
        help="Command to execute (default: run)"
    )
    parser.add_argument(
        "-p", "--port",
        type=int,
        default=DEFAULT_PORT,
        help=f"Port number (default: {DEFAULT_PORT})"
    )
    
    args = parser.parse_args()
    
    if args.command == "kill":
        kill_server(args.port)
    elif args.command == "restart":
        kill_server(args.port)
        run_server(args.port, auto_kill=False)
    else:  # run
        run_server(args.port)


if __name__ == "__main__":
    main()
