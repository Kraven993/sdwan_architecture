import subprocess
import time
import sys
import os
import signal

def run_simulation():
    print("Starting SD-WAN Simulation...")
    
    base_dir = os.path.dirname(os.path.abspath(__file__))
    print(f"Working directory: {base_dir}")

    # 1. Start Controller
    print("[1/3] Launching Controller (FastAPI)...")
    controller_process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "controller.main:app", "--reload", "--port", "8000"],
        cwd=base_dir,
        creationflags=subprocess.CREATE_NEW_CONSOLE if os.name == 'nt' else 0,
        shell=False
    )
    time.sleep(5) # Wait for startup

    # 2. Start Edge Agents
    agents = []
    locations = [
        ("NY-Branch", "New York, NY"),
        ("LA-Branch", "Los Angeles, CA"),
        ("London-HQ", "London, UK"),
        ("Tokyo-Hub", "Tokyo, JP"),
        ("Delhi-Office", "New Delhi, IN")
    ]

    print(f"[2/3] Spawning {len(locations)} Edge Agents...")
    agent_script = os.path.join(base_dir, "edge", "agent.py")
    if not os.path.exists(agent_script):
        print(f"ERROR: Edge agent script not found at {agent_script}")
        controller_process.terminate()
        return

    for site, loc in locations:
        p = subprocess.Popen(
            [sys.executable, agent_script, "--site", site, "--location", loc],
            cwd=base_dir,
            creationflags=subprocess.CREATE_NEW_CONSOLE if os.name == 'nt' else 0,
            shell=False
        )
        agents.append(p)
        time.sleep(1)

    print("[3/3] Simulation Running!")
    print("------------------------------------------------")
    print("-> Open Dashboard: dashboard/index.html")
    print("-> Press Ctrl+C to stop simulation")
    print("------------------------------------------------")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopping simulation...")
        controller_process.terminate()
        for a in agents:
            a.terminate()
        print("Done.")

if __name__ == "__main__":
    run_simulation()
