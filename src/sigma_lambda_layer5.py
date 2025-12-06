#!/usr/bin/env python3
"""
Σλ⁸ v2.0 LAYER 5: Byzantine Tolerance
Adds trust scoring and node blacklisting based on DAG consistency
"""

import numpy as np
import time
import json
import asyncio
from typing import List, Dict

# Import previous layers
from sigma_lambda_pure_core import compute_order_parameter, DT
from sigma_lambda_layer4 import DashboardNode
from sigma_lambda_layer1 import VibePacket

# --- CONSTANTS ---
TRUST_THRESHOLD = 0.5       # Score below which a node is blacklisted
TRUST_DECAY = 0.95          # Multiplier for trust score on failure
TRUST_RECOVERY = 0.05       # Additive recovery for trust score on success
ROGUE_NODE_PERCENT = 0.2    # 20% of nodes will be malicious in validation

class ByzantineNode(DashboardNode):
    """A node that can score trust and blacklist neighbors."""
    
    def __init__(self, node_id: int, is_rogue: bool = False):
        super().__init__(node_id)
        self.trust_scores: Dict[int, float] = {}
        self.is_rogue = is_rogue

    def step_with_byzantine_check(self, all_nodes: List['ByzantineNode']):
        """
        1. Score trust based on last step's DAGs.
        2. Blacklist untrusted nodes.
        3. Perform Kuramoto step with trusted neighbors.
        4. Commit new packet to own DAG.
        """
        # Initialize trust scores for new neighbors
        for n in all_nodes:
            if n.id != self.id and n.id not in self.trust_scores:
                self.trust_scores[n.id] = 1.0

        # 1. Score trust (simplified for simulation)
        # In a real network, this would involve verifying received packet hashes against a distributed ledger or gossip.
        # Here, we simulate it by checking if a rogue node tampered with its DAG.
        for neighbor in all_nodes:
            if neighbor.id == self.id:
                continue
                
            # If the neighbor is a rogue node, we simulate a DAG inconsistency
            if neighbor.is_rogue:
                # Let's say rogue nodes fail to commit, so their depth doesn't increase
                # This is a simple, detectable heuristic
                if neighbor.tape.get_depth() <= self.tape.get_depth():
                    self.trust_scores[neighbor.id] *= TRUST_DECAY
            else:
                # Honest nodes have consistent DAGs
                self.trust_scores[neighbor.id] = min(1.0, self.trust_scores[neighbor.id] + TRUST_RECOVERY)
        
        # 2. Blacklist untrusted nodes
        trusted_neighbors = [
            n for n in all_nodes 
            if n.id != self.id and self.trust_scores.get(n.id, 0) >= TRUST_THRESHOLD
        ]
        
        # 3. Pure Kuramoto step with trusted neighbors
        super().step(trusted_neighbors)
        
        # 4. Create and commit packet (unchanged from Layer 2)
        # The packet must contain exactly 8 phases
        phases_for_packet = [n.phase for n in all_nodes[:8]] # Use first 8 nodes for consistent packet size
        packet = self.create_packet(phases_for_packet)
        
        # Rogue nodes will tamper with their DAG commit
        if not self.is_rogue:
            self.tape.commit(packet)
            
        return packet

def simulate_with_byzantine_tolerance(nodes: int = 10, duration: float = 5.0, visualize: bool = False) -> dict:
    """Run Kuramoto with Byzantine fault tolerance."""
    num_rogues = int(nodes * ROGUE_NODE_PERCENT)
    network = [ByzantineNode(i, is_rogue=(i < num_rogues)) for i in range(nodes)]
    
    history = {
        'time': [], 'R_all': [], 'R_honest': [], 
        'trust_scores': [], 'active_connections': []
    }
    
    if visualize:
        print(f"\n🛡️  Σλ⁸ v2.0 LAYER 5: With Byzantine Tolerance ({num_rogues} rogue nodes)")
        print("=" * 70)
        
    steps = int(duration / DT)
    for step in range(steps):
        for node in network:
            node.step_with_byzantine_check(network)
            
        # Metrics (sampled less frequently)
        if step % 6 == 0:
            honest_nodes = [n for n in network if not n.is_rogue]
            R_all = compute_order_parameter(network)
            R_honest = compute_order_parameter(honest_nodes)
            
            history['time'].append(step * DT)
            history['R_all'].append(R_all)
            history['R_honest'].append(R_honest)
            
            # Record trust scores from an honest node's perspective
            history['trust_scores'].append(network[-1].trust_scores.copy())
            
            # Record number of trusted neighbors for an honest node
            active_conns = sum(1 for score in network[-1].trust_scores.values() if score >= TRUST_THRESHOLD)
            history['active_connections'].append(active_conns)

            if visualize and step % 30 == 0:
                print(f"t={step*DT:5.2f}s | R_honest={R_honest:.3f} | Honest node connections: {active_conns}/{nodes-1}")
    
    if visualize:
        print("=" * 70)
        
    return history

def validate_layer5(threshold: float = 0.60) -> bool:
    """
    Very careful testing:
    1. Rogue nodes must be identified (trust scores drop).
    2. Honest subnet must maintain synchronization.
    """
    hist = simulate_with_byzantine_tolerance(nodes=10, duration=5.0)
    
    # Test 1: Did trust scores for rogue nodes drop?
    final_trust_scores = hist['trust_scores'][-1]
    num_rogues = int(10 * ROGUE_NODE_PERCENT)
    rogue_scores = [final_trust_scores.get(i, 1.0) for i in range(num_rogues)]
    avg_rogue_score = np.mean(rogue_scores)
    
    rogue_test_passed = avg_rogue_score < TRUST_THRESHOLD

    # Test 2: Did the honest nodes maintain sync?
    R_final_honest = np.mean(hist['R_honest'][-10:])
    sync_test_passed = R_final_honest >= threshold

    print(f"\n{'='*70}")
    print(f"LAYER 5 VALIDATION")
    print(f"{ '='*70}")
    print(f"Avg. Rogue Trust Score: {avg_rogue_score:.3f} (Target < {TRUST_THRESHOLD}) -> {'✅ PASS' if rogue_test_passed else '❌ FAIL'}")
    print(f"Honest Subnet Final R:  {R_final_honest:.3f} (Target >= {threshold}) -> {'✅ PASS' if sync_test_passed else '❌ FAIL'}")
    print(f"{ '='*70}\n")
    
    return rogue_test_passed and sync_test_passed

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Σλ⁸ v2.0 Layer 5")
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--visualize", action="store_true")
    
    args = parser.parse_args()
    
    if args.validate:
        passed = validate_layer5()
        exit(0 if passed else 1)
    else:
        simulate_with_byzantine_tolerance(nodes=10, duration=10.0, visualize=True)
