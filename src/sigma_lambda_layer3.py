#!/usr/bin/env python3
"""
Σλ⁸ v2.0 LAYER 3: Lightweight Monitoring (Prometheus)
Adds metrics export WITHOUT changing Kuramoto dynamics
"""

import numpy as np
import time
from typing import List

# Import previous layers
from sigma_lambda_pure_core import compute_order_parameter, DT
from layer2_dag import DAGNode

# Import Prometheus client
from prometheus_client import start_http_server, Gauge, Histogram

# --- METRICS DEFINITION ---
# Keep metrics lightweight as requested
R_GAUGE = Gauge('sigma_lambda_order_parameter', 'Kuramoto Order Parameter R')
AVG_DAG_DEPTH_GAUGE = Gauge('sigma_lambda_avg_dag_depth', 'Average depth of Fractal Tapes')
NODE_COUNT_GAUGE = Gauge('sigma_lambda_node_count', 'Number of active nodes in simulation')
STEP_DURATION_SECONDS = Histogram('sigma_lambda_step_duration_seconds', 
                                  'Time taken for a single simulation step', 
                                  buckets=[0.001, 0.005, 0.01, 0.016, 0.025, 0.05])

class MonitoredNode(DAGNode):
    """
    A DAGNode that we can run in a monitored simulation.
    No new functionality, just a clear name for this layer.
    """
    pass

def simulate_with_monitoring(nodes: int = 8, duration: float = 5.0, visualize: bool = False) -> dict:
    """
    Run Kuramoto with DAG and Prometheus monitoring.
    Metrics are sampled every ~100ms.
    """
    network = [MonitoredNode(i) for i in range(nodes)]
    history = {'time': [], 'R': []}
    
    if visualize:
        print("\n📈 Σλ⁸ v2.0 LAYER 3: With Monitoring")
        print("=" * 60)
    
    steps = int(duration / DT)
    NODE_COUNT_GAUGE.set(len(network))

    for step in range(steps):
        step_start_time = time.perf_counter()
        
        # Network step (same as Layer 2)
        neighbors_map = {
            node.id: [n for n in network if n.id != node.id]
            for node in network
        }
        for node in network:
            node.step_with_dag(neighbors_map[node.id])
        
        # Metrics export (every 6 steps ~ 96ms)
        if step % 6 == 0:
            R = compute_order_parameter(network)
            avg_depth = np.mean([n.tape.get_depth() for n in network])
            
            R_GAUGE.set(R)
            AVG_DAG_DEPTH_GAUGE.set(avg_depth)
        
            # Record history for validation
            history['time'].append(step * DT)
            history['R'].append(R)

        step_duration = time.perf_counter() - step_start_time
        STEP_DURATION_SECONDS.observe(step_duration)

        if visualize and step % 30 == 0:
            R = compute_order_parameter(network)
            print(f"t={step*DT:5.2f}s | R={R:.3f} | Step duration: {step_duration*1000:.2f}ms")
    
    if visualize:
        print("=" * 60)
    
    return history

def validate_layer3(threshold: float = 0.65) -> bool:
    """Verify Layer 3 doesn't degrade performance"""
    # Don't start the HTTP server for validation
    hist = simulate_with_monitoring(duration=5.0)
    R_final = np.mean(hist['R'][-10:]) # Average over last ~1 second of samples
    
    print(f"\n{'='*60}")
    print(f"LAYER 3 VALIDATION")
    print(f"{ '='*60}")
    print(f"Final R:          {R_final:.3f}")
    print(f"Target R:         {threshold:.3f}")
    print(f"Status:           {'✅ PASS' if R_final >= threshold else '❌ FAIL'}")
    print(f"{ '='*60}\n")
    
    return R_final >= threshold

def main():
    """Main execution block to run the monitored simulation"""
    import argparse
    parser = argparse.ArgumentParser(description="Σλ⁸ v2.0 Layer 3")
    parser.add_argument("--nodes", type=int, default=8)
    parser.add_argument("--duration", type=float, default=float('inf'))
    parser.add_argument("--port", type=int, default=9090)
    parser.add_argument("--validate", action="store_true")
    
    args = parser.parse_args()
    
    if args.validate:
        passed = validate_layer3()
        exit(0 if passed else 1)
        
    # Start Prometheus HTTP server
    start_http_server(args.port)
    print(f"🔌 Prometheus exporter running on http://localhost:{args.port}/metrics")
    
    try:
        simulate_with_monitoring(args.nodes, args.duration, visualize=True)
    except KeyboardInterrupt:
        print("\n🛑 Monitoring stopped.")

if __name__ == "__main__":
    main()
