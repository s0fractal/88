#!/usr/bin/env python3
"""
Σλ⁸ v2.0 LAYER 4: WebSocket Dashboard
Adds throttled real-time updates WITHOUT changing dynamics
"""

import numpy as np
import time
import json
import asyncio
from typing import List

# Import previous layers
from sigma_lambda_pure_core import compute_order_parameter, DT
from sigma_lambda_layer3 import MonitoredNode, R_GAUGE, AVG_DAG_DEPTH_GAUGE, STEP_DURATION_SECONDS, NODE_COUNT_GAUGE

# Import networking libraries
import websockets

def compute_average_phase(nodes: List[MonitoredNode]) -> float:
    """Computes the circular mean of all node phases."""
    phases = np.array([n.phase for n in nodes])
    return np.angle(np.sum(np.exp(1j * phases)))

class DashboardNode(MonitoredNode):
    """A node that can be used in the dashboard simulation."""
    pass

async def simulate_with_dashboard(nodes: int = 8, duration: float = float('inf'), websocket=None, visualize: bool = False):
    """
    Run Kuramoto with all layers and send dashboard updates.
    Updates are sent at 10 FPS (every 100ms).
    """
    network = [DashboardNode(i) for i in range(nodes)]
    history = {'time': [], 'R': []}
    
    if visualize:
        print("\n🛰️  Σλ⁸ v2.0 LAYER 4: With WebSocket Dashboard")
        print("=" * 60)
    
    steps = int(duration / DT)
    NODE_COUNT_GAUGE.set(len(network))

    for step in range(steps):
        step_start_time = time.perf_counter()
        
        # Network step (from Layer 2)
        neighbors_map = {
            node.id: [n for n in network if n.id != node.id]
            for node in network
        }
        for node in network:
            node.step_with_dag(neighbors_map[node.id])
        
        # Prometheus & WebSocket update (every 6 steps ~ 96ms ~ 10 FPS)
        if step % 6 == 0:
            R = compute_order_parameter(network)
            avg_depth = np.mean([n.tape.get_depth() for n in network])
            avg_phase = compute_average_phase(network)
            
            # Layer 3: Prometheus Metrics
            R_GAUGE.set(R)
            AVG_DAG_DEPTH_GAUGE.set(avg_depth)
            
            # Layer 4: WebSocket Message
            if websocket:
                message = {
                    'R': R,
                    'avg_phase': avg_phase,
                    # 'T' is removed as per v2.0 architecture
                }
                await websocket.send(json.dumps(message))

            history['time'].append(step * DT)
            history['R'].append(R)

        step_duration = time.perf_counter() - step_start_time
        STEP_DURATION_SECONDS.observe(step_duration)

        if visualize and step % 30 == 0:
            R = compute_order_parameter(network)
            print(f"t={step*DT:5.2f}s | R={R:.3f} | Step duration: {step_duration*1000:.2f}ms")
        
        # Non-blocking sleep for async environment
        await asyncio.sleep(max(0, DT - step_duration))
    
    if visualize:
        print("=" * 60)
    
    return history

def validate_layer4(threshold: float = 0.65) -> bool:

    """Verify Layer 4 doesn't degrade performance"""

    

    async def run_sim_and_get_hist():

        # simulate_with_dashboard is async, so we await it

        return await simulate_with_dashboard(nodes=8, duration=5.0)

        

    # asyncio.run() will execute the async function and return its result

    hist = asyncio.run(run_sim_and_get_hist())

    

    R_final = np.mean(hist['R'][-10:])

    

    print(f"\n{'='*60}")

    print(f"LAYER 4 VALIDATION")

    print(f"{'='*60}")

    print(f"Final R:          {R_final:.3f}")

    print(f"Target R:         {threshold:.3f}")

    print(f"Status:           {'✅ PASS' if R_final >= threshold else '❌ FAIL'}")

    print(f"{'='*60}\n")

    

    return R_final >= threshold

async def dashboard_handler(websocket, path):
    """Handles WebSocket connections and runs the simulation."""
    print(f"📡 Client connected: {websocket.remote_address}")
    try:
        await simulate_with_dashboard(websocket=websocket, visualize=True)
    except websockets.exceptions.ConnectionClosed:
        print(f"🔌 Client disconnected: {websocket.remote_address}")
    except Exception as e:
        print(f"❌ Error in dashboard handler: {e}")

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Σλ⁸ v2.0 Layer 4")
    parser.add_argument("--port", type=int, default=8888, help="WebSocket server port")
    parser.add_argument("--validate", action="store_true", help="Run validation")
    
    args = parser.parse_args()
    
    if args.validate:
        passed = validate_layer4()
        exit(0 if passed else 1)
        
    start_server = websockets.serve(dashboard_handler, "localhost", args.port)
    
    print(f"🛰️  Dashboard WebSocket server running on ws://localhost:{args.port}")
    asyncio.get_event_loop().run_until_complete(start_server)
    asyncio.get_event_loop().run_forever()

if __name__ == "__main__":
    main()
