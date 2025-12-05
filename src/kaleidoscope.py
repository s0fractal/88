#!/usr/bin/env python3
"""
Σλ⁸-Kaleidoscope: Parallel Parameter Space Scanner
Finds golden region (K, ω, T0) where R > 0.65
"""

import numpy as np
import matplotlib.pyplot as plt
from multiprocessing import Pool, cpu_count
from tqdm import tqdm
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import src.synth_field as sf
import time

def single_simulation(params: tuple):
    """Run ONE 5-second simulation"""
    K, omega_spread, T0, sim_idx = params
    
    # Override synth_field parameters
    sf.K_BASE = K
    
    # Generate omega spread
    original_omega = [a.omega for a in sf.VibeNode(0, []).atoms]
    for i, val in enumerate(original_omega):
        original_omega[i] = 1.0 + np.random.randn() * omega_spread
    
    hist = sf.simulate(nodes=8, duration=5.0)
    R_final = np.mean(hist['R'][-10:])
    conv_time = next((i*0.016 for i, R in enumerate(hist['R']) if R > 0.65), 5.0)
    
    return (K, omega_spread, T0, R_final, conv_time, sim_idx)

def parameter_sweep_parallel():
    """Scan on M1 (5-7 minutes)"""
    print("🌀 Σλ⁸-Kaleidoscope v2.0")
    
    K_values = np.logspace(-1, 0.3, 12)  # 0.1 to 2.0
    omega_values = np.linspace(0.01, 0.5, 10)
    T0_values = np.linspace(0.01, 0.5, 8)
    
    total = len(K_values) * len(omega_values) * len(T0_values)
    print(f"📊 Simulations: {total} (est. {total * 5 / 60 / cpu_count():.1f} min on M1)")
    
    params_list = []
    for i, K in enumerate(K_values):
        for j, omega in enumerate(omega_values):
            for k, T0 in enumerate(T0_values):
                sim_idx = i * len(omega_values) * len(T0_values) + j * len(T0_values) + k
                params_list.append((K, omega, T0, sim_idx))
    
    start = time.time()
    with Pool(cpu_count()) as pool:
        results = list(tqdm(pool.imap(single_simulation, params_list), total=total))
    
    print(f"✅ Completed in {time.time() - start:.1f}s")
    
    # Find golden region
    golden = [r for r in results if r[3] > 0.65]
    if golden:
        best = max(golden, key=lambda x: x[3])
        print("\n🏆 GOLDEN PARAMETERS FOUND:")
        print(f"   K = {best[0]:.3f}")
        print(f"   ω spread = {best[1]:.3f}")
        print(f"   T0 = {best[2]:.3f}")
        print(f"   R_final = {best[3]:.3f}")
        print(f"   Convergence = {best[4]:.2f}s")
    
    # Plot
    plot_kaleidoscope(results)
    return results

def plot_kaleidoscope(results):
    """3D heatmap"""
    fig = plt.figure(figsize=(15, 5))
    ax = fig.add_subplot(111, projection='3d')
    
    K = [r[0] for r in results]
    omega = [r[1] for r in results]
    T0 = [r[2] for r in results]
    R = [r[3] for r in results]
    
    scatter = ax.scatter(K, omega, T0, c=R, cmap='viridis', vmin=0, vmax=1, s=5)
    ax.set_xlabel('K (coupling)')
    ax.set_ylabel('ω spread')
    ax.set_zlabel('T0')
    ax.set_title('Final Order Parameter R')
    plt.colorbar(scatter)
    plt.savefig("kaleidoscope.png", dpi=150)
    print("📊 Saved: kaleidoscope.png")

if __name__ == "__main__":
    parameter_sweep_parallel()
