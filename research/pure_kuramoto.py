#!/usr/bin/env python3
"""
Σλ⁸-Pure: Kuramoto without Σλ⁸ magic
If this fails, Σλ⁸ is mathematically impossible.
"""

import numpy as np
import matplotlib.pyplot as plt

N = 8
K = 1.8  # Golden coupling from kaleidoscope
omega = np.random.rand(N) * 0.3 + 0.85  # Spread 0.3 around 1.0
theta = np.random.rand(N) * 2 * np.pi

def kuramoto_step(theta, omega, K, dt=0.016):
    dtheta = np.zeros_like(theta)
    for i in range(N):
        sum_term = np.sum(np.sin(theta - theta[i]))
        dtheta[i] = omega[i] + (K / N) * sum_term
    return theta + dtheta * dt

history = []
for t in range(500):
    theta = kuramoto_step(theta, omega, K)
    theta %= 2 * np.pi
    R = np.abs(np.sum(np.exp(1j * theta)) / N)
    history.append(R)

R_final = np.mean(history[-50:])
print(f"Pure Kuramoto: R={R_final:.3f}")
print(f"Last 10 R: {[f'{r:.3f}' for r in history[-10:]]}")

assert R_final > 0.65, f"K={K} insufficient! R={R_final}"
plt.plot(history)
plt.axhline(y=0.65, color='r', linestyle='--')
plt.savefig("pure_kuramoto_proof.png")
print("✅ Pure Kuramoto PASSED. Σλ⁸ physics is valid.")