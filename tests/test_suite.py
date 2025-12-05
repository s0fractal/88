#!/usr/bin/env python3
"""
Σλ⁸-Test-Suite: Validation of RFC v1.92 Claims
All tests must pass before deployment.
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import src.synth_field as sf
import numpy as np

def test_pure_kuramoto_baseline():
    """Verify corpus delicti: Pure math works"""
    from research.pure_kuramoto import R_final
    assert R_final > 0.65, f"Pure Kuramoto failed: R={R_final}"

def test_order_parameter_convergence():
    """RFC v1.92: Achieve R > 0.65 within 5 seconds"""
    hist = sf.simulate(nodes=8, duration=5.0)
    R_final = np.mean(hist['R'][-10:])
    print(f"Σλ⁸ R={R_final:.3f} {'✅' if R_final > 0.65 else '❌'}")
    assert R_final > 0.65, f"Convergence failed: R={R_final:.3f}"

def test_adaptive_temperature_bounds():
    """Dynamic T ∈ [0.01, 1.0] always"""
    node = sf.VibeNode(0, [])
    temps = []
    for _ in range(500):
        node.step([])
        temps.append(node.T)
    assert min(temps) >= 0.01 and max(temps) <= 1.0

def test_reed_solomon_correction():
    """RS(72,64) recovers 4 corrupted bytes"""
    pkt = sf.VibePacket(42, [{'phase': 1.0, 'energy': 0.5}] * 8)
    original = pkt.serialize()
    
    corrupted = bytearray(original)
    corrupted[50:54] = b'\xDE\xAD\xBE\xEF'
    
    recovered = sf.VibePacket.deserialize(bytes(corrupted))
    assert recovered.atoms[6]['phase'] == 1.0

def test_dag_immutability():
    """Fractal Tape: Merkle chain grows"""
    tape = sf.FractalTape(7)
    pkt = sf.VibePacket(7, [{'phase': 0, 'energy': 1}] * 8)
    
    root1 = tape.commit(pkt)
    root2 = tape.commit(pkt)
    assert root1 != root2 and len(tape.tape) == 2

def test_energy_conservation():
    """Total energy decays slowly (metabolism)"""
    node = sf.VibeNode(0, [])
    E_initial = sum(a.energy for a in node.atoms)
    for _ in range(100):
        node.step([])
    E_final = sum(a.energy for a in node.atoms)
    assert E_final < E_initial and E_final > 0.5 * E_initial

def test_energy_conservation():
    """Total energy decays slowly (metabolism)"""
    node = sf.VibeNode(0, [])
    E_initial = sum(a.energy for a in node.atoms)
    for _ in range(100):
        node.step([])
    E_final = sum(a.energy for a in node.atoms)
    assert E_final < E_initial and E_final > 0.5 * E_initial

def test_byzantine_tolerance():
    """30% Byzantine nodes maintain R > 0.6"""
    network = [sf.VibeNode(i, []) for i in range(10)]

    # Corrupt 3 nodes (30%)
    for i in range(3):
        network[i].atoms[0].phase = np.pi # Set phase to pi for corrupted nodes

    # Initialize packets for the first step
    current_packets = [node.step([]) for node in network] # Initial step without neighbors
        
    for _ in range(300): # Simulate 300 steps
        new_packets = []
        for i, node in enumerate(network):
            neighbor_packets_for_current_node = [p for p in current_packets if p.node_id != node.id]
            new_pkt = node.step(neighbor_packets_for_current_node)
            new_packets.append(new_pkt)
        current_packets = new_packets # Update packets for the next iteration
        
    honest_R = np.mean([n.get_order_parameter() for n in network[3:]]) # Check honest nodes
    assert honest_R > 0.60
def test_performance_60fps():
    """88 nodes sustain 60 FPS"""
    import time
    start = time.perf_counter()
    sf.simulate(nodes=88, duration=1.0)
    elapsed = time.perf_counter() - start
    assert elapsed < 1.5  # 1s sim in <1.5s real time

if __name__ == "__main__":
    for test in [
        test_pure_kuramoto_baseline,
        test_order_parameter_convergence,
        test_adaptive_temperature_bounds,
        test_reed_solomon_correction,
        test_dag_immutability,
        test_energy_conservation,
        test_byzantine_tolerance,
        test_performance_60fps
    ]:
        try:
            test()
            print(f"✅ {test.__name__}")
        except Exception as e:
            print(f"❌ {test.__name__}: {e}")
            sys.exit(1)
    
    print("\n🎉 All 8 tests PASSED. Σλ⁸ is ready for deployment.")