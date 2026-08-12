import subprocess
import time
import sys
import os

def run_agents():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    agents = []
    locations = [
        ("NY-Branch", "New York, NY"),
        ("LA-Branch", "Los Angeles, CA"),
        ("London-HQ", "London, UK"),
        ("Tokyo-Hub", "Tokyo, JP"),
        ("Delhi-Office", "New Delhi, IN")
    ]

    print(f"Spawning {len(locations)} Edge Agents...")
    agent_script = os.path.join(base_dir, "edge", "agent.py")

    for site, loc in locations:
        p = subprocess.Popen(
            [sys.executable, agent_script, "--site", site, "--location", loc],
            cwd=base_dir,
            creationflags=subprocess.CREATE_NEW_CONSOLE if os.name == 'nt' else 0,
            shell=False
        )
        agents.append(p)
        time.sleep(1)

    print("Agents Running! Press Ctrl+C to stop.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopping agents...")
        for a in agents:
            a.terminate()

if __name__ == "__main__":
    run_agents()
