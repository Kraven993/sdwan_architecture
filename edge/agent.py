import asyncio
import aiohttp
import random
import sys
import uuid
import datetime
import argparse
import logging

# --- Logging Setup ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - [%(name)s] - %(levelname)s - %(message)s')

class EdgeAgent:
    def __init__(self, site_name, location, controller_url="http://localhost:8000"):
        # Generate a stable UUID based on the site name so it reconnects as the same device
        self.device_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, site_name))[:8]
        self.site_name = site_name
        self.location = location
        self.controller_url = controller_url
        self.logger = logging.getLogger(f"Agent-{site_name}")
        
        self.links = [
            {"id": f"{self.device_id}-mpls", "type": "MPLS", "provider": "AT&T"},
            {"id": f"{self.device_id}-inet", "type": "INTERNET", "provider": "Comcast"}
        ]
        self.is_registered = False

    async def register(self):
        """Attempts to register with the controller. Returns True on success."""
        self.logger.info(f"Attempting to register with {self.controller_url}...")
        async with aiohttp.ClientSession() as session:
            try:
                payload = {
                    "site_id": self.site_name,
                    "device_id": self.device_id,
                    "display_name": f"Router-{self.site_name}",
                    "location": self.location
                }
                async with session.post(f"{self.controller_url}/api/register", json=payload) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        self.logger.info(f"Registered successfully! ID: {data['device_id']}")
                        self.is_registered = True
                        return True
                    else:
                        self.logger.error(f"Registration failed: {resp.status} - {await resp.text()}")
                        return False
            except Exception as e:
                self.logger.error(f"Registration error: {e}")
                return False

    async def generate_telemetry(self):
        telemetry = {
            "device_id": self.device_id,
            "timestamp": datetime.datetime.now().isoformat(),
            "cpu_usage": round(random.uniform(10, 60), 1),
            "memory_usage": round(random.uniform(20, 80), 1),
            "links": []
        }

        for link in self.links:
            # Simulate realistic network conditions
            base_latency = 5 if link["type"] == "MPLS" else 20
            jitter_add = random.uniform(0, 5)
            latency = base_latency + random.uniform(0, 10)
            
            # Occasional spike
            if random.random() > 0.95:
                latency += random.uniform(50, 150)
                self.logger.warning(f"High Latency Event on {link['type']}!")

            telemetry["links"].append({
                "link_id": link["id"],
                "type": link["type"],
                "provider": link["provider"],
                "status": "UP",
                # Nested stats object matching Controller model
                "stats": {
                    "latency_ms": round(latency, 1),
                    "jitter_ms": round(jitter_add, 1),
                    "packet_loss_pct": round(random.uniform(0, 0.5), 2),
                    "bandwidth_usage_mbps": round(random.uniform(1, 50), 1)
                }
            })
        
        return telemetry

    async def run(self):
        """Main loop with self-healing capabilities."""
        async with aiohttp.ClientSession() as session:
            while True:
                if not self.is_registered:
                    success = await self.register()
                    if not success:
                        await asyncio.sleep(5) # Backoff before retry
                        continue

                # Normal Operation: Send Telemetry
                try:
                    telemetry = await self.generate_telemetry()
                    async with session.post(f"{self.controller_url}/api/telemetry/{self.device_id}", json=telemetry) as resp:
                        if resp.status == 200:
                            # Healthy
                            pass
                        elif resp.status == 404:
                            # Critical: Controller forgot us (e.g. restart). Re-register immediately.
                            self.logger.critical("Controller returned 404. Re-registering...")
                            self.is_registered = False
                        else:
                            self.logger.warning(f"Telemetry failed: {resp.status}")
                except aiohttp.ClientConnectorError:
                    self.logger.error("Connection lost to Controller. Retrying...")
                    self.is_registered = False
                    await asyncio.sleep(3)
                except Exception as e:
                    self.logger.error(f"Unexpected error: {e}")
                    await asyncio.sleep(1)
                
                await asyncio.sleep(2)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--site", type=str, default="Branch-1")
    parser.add_argument("--location", type=str, default="New York, NY")
    parser.add_argument("--url", type=str, default="http://localhost:8000")
    args = parser.parse_args()

    agent = EdgeAgent(args.site, args.location, args.url)
    try:
        asyncio.run(agent.run())
    except KeyboardInterrupt:
        print("Agent stopping...")
