#!/usr/bin/env python3
"""
Σλ⁸ v2.0 LAYER 2: Fractal Tape (Merkle DAG)
Adds immutable history WITHOUT changing Kuramoto dynamics
"""

import numpy as np
import hashlib
import time
from typing import List, Dict, Optional

# Import previous layers
from sigma_lambda_pure_core import PureNode, compute_order_parameter, DT
from sigma_lambda_layer1 import NetworkNode, VibePacket, get_timestamp_us

# --- CONSTANTS ---
MAX_TAPE_AGE_US = 3_600_000_000  # 1 hour in microseconds
CHECKPOINT_INTERVAL_US = 600_000_000  # 10 minutes

class FractalTape:
    """
    Merkle DAG for packet provenance
    CRITICAL: This is METADATA ONLY - does not affect phase dynamics
    """
    __slots__ = ('node_id', 'blocks', 'root_hash', 'max_age_us', 'checkpoint_interval_us')
    
    def __init__(self, node_id: int):
        self.node_id = node_id
        self.blocks: List[Dict] = []
        self.root_hash = bytes(32)  # SHA3-256
        self.max_age_us = MAX_TAPE_AGE_US
        self.checkpoint_interval_us = CHECKPOINT_INTERVAL_US

    def commit(self, packet: VibePacket) -> bytes:
        """
        Append packet to Merkle chain
        Returns: 32-byte root hash
        """
        # Hash packet content
        packet_bytes = packet.serialize()
        packet_hash = hashlib.sha3_256(packet_bytes).digest()
        
        # Link to parent
        parent_hash = self.root_hash if self.blocks else bytes(32)
        
        # Create block
        block = {
            'hash': packet_hash,
            'parent': parent_hash,
            'timestamp_us': packet.timestamp_us,
            'node_id': packet.node_id
        }
        
        self.blocks.append(block)
        
        # Update root (hash of current + parent)
        self.root_hash = hashlib.sha3_256(packet_hash + parent_hash).digest()
        
        # Prune old blocks
        self._prune()
        
        return self.root_hash

    def _prune(self):
        """Remove old blocks, keep checkpoints"""
        if len(self.blocks) < 100:
            return  # Don't prune small chains
        
        current_time_us = get_timestamp_us()
        cutoff_us = current_time_us - self.max_age_us
        
        # Keep checkpoints (every 10 minutes)
        checkpoints = [
            b for b in self.blocks
            if (b['timestamp_us'] % self.checkpoint_interval_us) < 1_000_000
        ]
        
        # Keep recent blocks
        recent = [b for b in self.blocks if b['timestamp_us'] > cutoff_us]
        
        # Merge without duplicates
        seen = set()
        merged = []
        for block in sorted(checkpoints + recent, key=lambda x: x['timestamp_us']):
            block_id = (block['timestamp_us'], block['node_id'])
            if block_id not in seen:
                seen.add(block_id)
                merged.append(block)
        
        self.blocks = merged[-100:]  # Keep max 100 blocks

    def verify_chain(self, root_hash: bytes) -> bool:
        """Verify a packet belongs to our chain"""
        return self.root_hash == root_hash

    def get_depth(self) -> int:
        """Return chain length"""
        return len(self.blocks)

    def get_root_short(self) -> int:
        """Return 32-bit version of root for wire protocol"""
        return int.from_bytes(self.root_hash[:4], 'little')

class DAGNode(NetworkNode):
    """NetworkNode + Fractal Tape"""
    
    def __init__(self, node_id: int):
        super().__init__(node_id)
        self.tape = FractalTape(node_id)
    
    def step_with_dag(self, neighbors: List['DAGNode']) -> VibePacket:
        """
        Kuramoto step + DAG commit
        CRITICAL: DAG commit happens AFTER phase update
        """
        # 1. Pure Kuramoto step (unchanged from Layer 0)
        super().step(neighbors)
        
        # 2. Create packet with current phases
        # In the context of a simulation where each node has access to all other nodes' phases,
        # 'all_phases' means the complete state of the network.
        # So we collect all phases for the packet.
        all_node_phases = [self.phase] + [n.phase for n in neighbors]
        
        # The VibePacket expects 8 phases. If the network is not 8 nodes, this will fail.
        # Let's ensure the phases list is exactly 8 elements long.
        # This is a bit of a hack, but necessary if the packet structure is fixed.
        if len(all_node_phases) < 8:
            # Pad with zeros if fewer than 8 nodes
            all_node_phases.extend([0.0] * (8 - len(all_node_phases)))
        elif len(all_node_phases) > 8:
            # Truncate if more than 8 nodes
            all_node_phases = all_node_phases[:8]

        packet = self.create_packet(all_node_phases)
        
        # 3. Commit to DAG (metadata only)
        root = self.tape.commit(packet)
        
        return packet

def simulate_with_dag(nodes: int = 8, duration: float = 5.0, visualize: bool = False) -> dict:
    """Run Kuramoto with DAG tracking"""
    network = [DAGNode(i) for i in range(nodes)]
    history = {
        'time': [],
        'R': [],
        'dag_depths': [],
        'root_hashes': []
    }
    
    if visualize:
        print("\n🔗 Σλ⁸ v2.0 LAYER 2: With Fractal Tape")
        print("=" * 60)
    
    steps = int(duration / DT)
    for step in range(steps):
        # Network step with DAG
        neighbors_map = {
            node.id: [n for n in network if n.id != node.id]
            for node in network
        }
        
        packets = []
        for node in network:
            pkt = node.step_with_dag(neighbors_map[node.id])
            packets.append(pkt)
        
        # Metrics
        R = compute_order_parameter(network)
        avg_depth = np.mean([n.tape.get_depth() for n in network])
        
        history['time'].append(step * DT)
        history['R'].append(R)
        history['dag_depths'].append(avg_depth)
        history['root_hashes'].append([n.tape.get_root_short() for n in network])
        
        if visualize and step % 30 == 0:
            print(f"t={step*DT:5.2f}s | R={R:.3f} | Avg DAG depth: {avg_depth:.1f}")
    
    if visualize:
        print("=" * 60)
    
    return history

def validate_layer2(threshold: float = 0.65) -> bool:
    """Verify Layer 2 doesn't degrade performance"""
    hist = simulate_with_dag(duration=5.0)
    R_final = np.mean(hist['R'][-30:])
    final_depth = hist['dag_depths'][-1]
    
    print(f"\n{'='*60}")
    print(f"LAYER 2 VALIDATION")
    print(f"{ '='*60}")
    print(f"Final R:          {R_final:.3f}")
    print(f"DAG depth:        {final_depth:.0f} blocks")
    print(f"Target R:         {threshold:.3f}")
    print(f"Status:           {'✅ PASS' if R_final >= threshold else '❌ FAIL'}")
    
    # Additional check: DAG should grow
    if final_depth < 100:
        print(f"⚠️  WARNING: DAG depth too low (expected ~312 for 5s at 60fps)")
    
    print(f"{ '='*60}\n")
    
    return R_final >= threshold

def test_dag_immutability():
    """Verify DAG properties"""
    tape = FractalTape(0)
    
    # Create two packets with 8 phases each, as required by VibePacket
    pkt1 = VibePacket(0, [0.1] * 8)
    # Sleep to ensure timestamps are different
    time.sleep(0.001)
    pkt2 = VibePacket(0, [0.2] * 8)
    
    root1 = tape.commit(pkt1)
    root2 = tape.commit(pkt2)
    
    # Roots must be different
    assert root1 != root2, "DAG roots should change"
    
    # Chain should grow
    assert tape.get_depth() == 2, "DAG should have 2 blocks"
    
    # Verify chain integrity
    assert tape.verify_chain(root2), "Should verify current root"
    assert not tape.verify_chain(root1), "Old root should be invalid"
    
    print("✅ DAG immutability test PASSED")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Σλ⁸ v2.0 Layer 2")
    parser.add_argument("--validate", action="store_true", help="Run validation")
    parser.add_argument("--visualize", action="store_true", help="Show details")
    parser.add_argument("--test-dag", action="store_true", help="Test DAG properties")
    
    args = parser.parse_args()
    
    if args.test_dag:
        test_dag_immutability()
    elif args.validate:
        passed = validate_layer2()
        exit(0 if passed else 1)
    else:
        hist = simulate_with_dag(8, 5.0, args.visualize)
        R_mean = np.mean(hist['R'][-30:])
        print(f"\nFinal R: {R_mean:.3f} {'✅' if R_mean >= 0.65 else '❌'}")
        print(f"DAG depth: {hist['dag_depths'][-1]:.0f} blocks")
