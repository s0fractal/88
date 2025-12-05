#!/usr/bin/env python3
"""
Σλ⁸-Stream: WebSocket real-time dashboard
"""

import asyncio, websockets, json
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import src.synth_field as sf
import numpy as np

class StreamServer:
    def __init__(self, nodes: int):
        self.network = [sf.VibeNode(i, [j for j in range(nodes) if j != i]) 
                       for i in range(nodes)]
        self.step = 0
    
    async def handler(self, websocket, path):
        print(f"📡 Client connected: {websocket.remote_address}")
        try:
            # Initialize packets for the first step, or dummy packets
            # For initial step, nodes have no neighbors to listen to
            current_packets = [node.step([]) for node in self.network] 

            while True:
                new_packets = []
                for i, node in enumerate(self.network):
                    # For each node, collect packets from all OTHER nodes from the *previous* step
                    neighbor_packets_for_current_node = [p for p in current_packets if p.node_id != node.id]
                    
                    # Step the node and get its new packet
                    new_pkt = node.step(neighbor_packets_for_current_node)
                    new_packets.append(new_pkt)
                
                current_packets = new_packets # Update packets for the next iteration
                
                data = {
                    "step": self.step,
                    "R": np.mean([n.get_order_parameter() for n in self.network]),
                    "T": np.mean([n.T for n in self.network]),
                    "lyap": np.mean([p.lyapunov for p in new_packets]), # Use new_packets for lyapunov
                    "energy": np.sum([a.energy for n in self.network for a in n.atoms]),
                    "atoms": [{"phase": a.phase, "energy": a.energy} 
                             for n in self.network[:8] for a in n.atoms[:8]]
                }
                
                await websocket.send(json.dumps(data))
                await asyncio.sleep(0.016)
                self.step += 1
        except:
            pass

if __name__ == "__main__":
    async def main():
        server = StreamServer(nodes=8)
        async with websockets.serve(server.handler, "localhost", 8888):
            print("🔌 WebSocket: ws://localhost:8888/stream")
            await asyncio.Future()  # run forever

    asyncio.run(main())
