# Improved Vibrane prototype: wave-corpuscular hybrid with better coherence, energy budget, folding, snapshots.
import numpy as np
import matplotlib.pyplot as plt
from dataclasses import dataclass, field
from typing import List, Optional
import uuid, math, statistics, os, random

# --- CONFIGURATION ---
DT = 0.1
COHERENCE_THRESHOLD = 0.65
ENERGY_BUDGET = 12.0  # Maximum energy capacity of a vibrane (sum of absorbed glyph energies)
DAMPING_FACTOR = 0.06  # smoothing strength when folding
HISTORY_MAX = 500      # cap history length to keep memory bounded
SEED = 42
np.random.seed(SEED)
random.seed(SEED)

@dataclass
class Glyph:
    """Wave-packet / discrete intent unit"""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    phase: float = 0.0       # radians 0..2pi
    energy: float = 1.0      # amplitude
    content: str = "RAW"     # semantic payload (not used here)
    timestamp: float = 0.0

    def spectrum(self, window_len: int = 8):
        """Simple pseudo-spectrum derived from phase transitions - used as lightweight spectral signature"""
        # Represent glyph as sinusoid over a short window proportional to energy
        t = np.linspace(0, 1, window_len)
        sig = self.energy * np.sin(2 * np.pi * (1 + self.energy*0.1) * t + self.phase)
        return np.fft.rfft(sig)

class Vibrane:
    """
    Improved Vibrane: state as phases vector; energy accounting; coherent absorb; safe fold_backward.
    """
    def __init__(self, vector_len: int = 8):
        self.id = str(uuid.uuid4())[:8]
        # store phases for each "atom" in membrane; initialize small random phases to avoid degenerate mean
        self.state_phases = np.random.uniform(0, 2*np.pi, size=vector_len)
        self.vector_len = vector_len
        self.history: List[np.ndarray] = []  # history of state_phases snapshots
        self.age = 0.0
        self.stability = 0.0  # 0..1
        self.absorbed_energy = 0.0  # sum of energies currently stored
        self.snapshots = []

    def _mean_phase(self):
        # robust mean phase of the membrane
        return np.angle(np.mean(np.exp(1j * self.state_phases)))

    def coherence_check(self, glyph: Glyph) -> float:
        """
        Combine phase similarity and spectral similarity to get coherence in [0,1].
        """
        membrane_phase = self._mean_phase()
        # phase similarity: cos of difference -> map from -1..1 to 0..1
        phase_diff = np.angle(np.exp(1j*(glyph.phase - membrane_phase)))
        phase_sim = (math.cos(phase_diff) + 1) / 2.0

        # spectral similarity: compare glyph spectrum with short-time membrane spectrum built from history
        # Build membrane pseudo-spectrum from recent history or current state
        hist_len = min(8, max(1, len(self.history)))
        if hist_len >= 1:
            # synthesize a short signal from phases (project phases to sine wave)
            t = np.linspace(0, 1, hist_len)
            mem_sig = np.zeros(hist_len)
            for i, ph in enumerate(self.state_phases[:hist_len]):
                mem_sig[i] = np.sin(ph)
            mem_spec = np.fft.rfft(mem_sig)
            glyph_spec = glyph.spectrum(window_len=hist_len)
            # cosine similarity of spectra magnitudes
            num = np.dot(np.abs(mem_spec), np.abs(glyph_spec))
            den = (np.linalg.norm(np.abs(mem_spec)) * np.linalg.norm(np.abs(glyph_spec)) + 1e-9)
            spec_sim = float(num/den)
            # normalize to 0..1 (cosine similarity naturally 0..1 for non-negative mags)
            spec_sim = max(0.0, min(1.0, spec_sim))
        else:
            spec_sim = 0.5  # neutral if no history

        # energy-based preference: glyphs with energy comparable to membrane's capacity are favored
        energy_pref = 1.0 - (abs(self.absorbed_energy - glyph.energy) / (ENERGY_BUDGET + 1e-9))
        energy_pref = max(0.0, min(1.0, energy_pref))

        # combined coherence
        alpha, beta, gamma = 0.6, 0.3, 0.1
        coherence = alpha * phase_sim + beta * spec_sim + gamma * energy_pref
        return coherence

    def absorb(self, glyph: Glyph) -> bool:
        """
        Try to incorporate a glyph into the membrane.
        Returns True if accepted and integrated.
        """
        c = self.coherence_check(glyph)

        # capacity check: do not exceed energy budget by more than a small margin
        if self.absorbed_energy + glyph.energy > ENERGY_BUDGET * 1.05:
            # reject due to budget overflow
            print(f"[{self.age:.2f}] 🛑 REJECT (Budget): Glyph {glyph.id} | c={c:.2f} | E={glyph.energy:.2f}")
            return False

        if c >= COHERENCE_THRESHOLD:
            # accept
            # impact modifies phases locally as weighted push toward glyph.phase
            push_strength = 0.12 * glyph.energy  # scaled by energy
            target = np.ones(self.vector_len) * glyph.phase
            # update phases via circular difference
            diff = np.angle(np.exp(1j*(target - self.state_phases)))
            self.state_phases = (self.state_phases + push_strength * diff) % (2*np.pi)

            # record history snapshot
            self.history.append(self.state_phases.copy())
            if len(self.history) > HISTORY_MAX:
                self.history.pop(0)
            self.absorbed_energy += glyph.energy
            # recompute stability roughly as inverse of variance across recent history
            self._recompute_stability()
            print(f"[{self.age:.2f}] 🟢 ABSORB: Glyph {glyph.id} | c={c:.2f} | E={glyph.energy:.2f} -> Integrated")
            return True
        else:
            # reject as noise, possibly reflect (no energy change)
            print(f"[{self.age:.2f}] 🛡️ REJECT: Glyph {glyph.id} | c={c:.2f}")
            return False

    def _recompute_stability(self):
        if len(self.history) < 2:
            self.stability = 0.0
            return
        window = np.stack(self.history[-min(16, len(self.history)):], axis=0)
        # measure variance of instantaneous mean phase across window
        means = np.angle(np.mean(np.exp(1j*window), axis=1))
        var = np.var(means)
        self.stability = 1.0 / (1.0 + var)

    def snapshot(self):
        s = self.state_phases.copy()
        self.snapshots.append(s)
        return s

    def fold_backward(self, steps: int = 5, non_destructive: bool = True):
        """
        Reverse-fold smoothing to reduce entropy and form a candidate vibrane core.
        If non_destructive, operates on a copy and returns the candidate; caller decides to commit.
        """
        if len(self.history) < steps:
            print(f"[{self.age:.2f}] ⚠️ FOLD SKIPPED: insufficient history ({len(self.history)} < {steps})")
            return None

        # operate on recent window (copy)
        window = np.stack(self.history[-steps:], axis=0).astype(float)
        # 1) outlier removal per-dimension using z-score threshold
        for dim in range(window.shape[1]):
            col = window[:, dim]
            m = np.mean(col)
            s = np.std(col) + 1e-9
            z = (col - m) / s
            # points with z > 2.0 are clamped to mean
            outliers = np.abs(z) > 2.0
            if np.any(outliers):
                col[outliers] = m
                window[:, dim] = col

        # 2) smoothing pass: exponential moving toward mean of window
        mean_vec = np.mean(window, axis=0)
        smoothed = window.copy()
        for i in range(window.shape[0]):
            smoothed[i] = smoothed[i] * (1 - DAMPING_FACTOR) + mean_vec * DAMPING_FACTOR

        candidate_state = smoothed[-1]  # last corrected snapshot becomes candidate state

        # 3) damping global oscillation slightly (reduce amplitude of phase deviations)
        # map phases to complex unit circle, damp vector length toward 1 with factor
        complex_vec = np.exp(1j * candidate_state)
        angles = np.angle(complex_vec)
        # optionally reduce angular spread (move toward mean phase)
        mean_phase = np.angle(np.mean(complex_vec))
        ang_diff = np.angle(np.exp(1j*(angles - mean_phase)))
        candidate_state = (mean_phase + (1 - DAMPING_FACTOR) * ang_diff) % (2*np.pi)

        # compute candidate stability metric
        cand_var = np.var(np.angle(np.exp(1j*candidate_state)))
        candidate_stability = 1.0 / (1.0 + cand_var)

        print(f"[{self.age:.2f}] 🌀 FOLDBACK produced candidate (stability={candidate_stability:.4f})")

        if non_destructive:
            return candidate_state, candidate_stability
        else:
            # commit changes into vibrane
            self.state_phases = candidate_state
            self.history[-1] = candidate_state.copy()
            self._recompute_stability()
            return self.state_phases, self.stability

    def tick(self):
        self.age += DT
        # small leakage of absorbed energy over time (metabolism)
        self.absorbed_energy = max(0.0, self.absorbed_energy * (1 - 0.001))
        # natural drift: small random phase diffusion
        self.state_phases = (self.state_phases + np.random.normal(scale=0.002, size=self.vector_len)) % (2*np.pi)
        # record occasional snapshots
        if random.random() < 0.15:
            self.snapshot()

# --- SIMULATION ---
def run_vibrane_simulation(seed=SEED, steps=60, inject_reversal_at=None):
    np.random.seed(seed)
    random.seed(seed)
    v = Vibrane(vector_len=8)
    timeline_stability = []
    timeline_energy = []
    timeline_coherence_accepts = 0

    for i in range(steps):
        v.tick()
        # create glyph with some underlying target phase that slowly changes
        target_phase = (np.sin(i * 0.05) * 0.5 + 0.5) * 2 * np.pi  # drifting target
        g = Glyph(phase=np.random.vonmises(mu=target_phase, kappa=2.0), energy=np.random.uniform(0.4, 1.2))
        accepted = v.absorb(g)
        if accepted:
            timeline_coherence_accepts += 1

        # periodically fold backward to form candidate
        if i > 0 and i % 10 == 0:
            cand = v.fold_backward(steps=8, non_destructive=True)
            if cand:
                candidate_state, candidate_stability = cand
                # heuristics: commit candidate if stability improves
                if candidate_stability > v.stability + 0.02:
                    v.state_phases = candidate_state.copy()
                    v.history[-1] = candidate_state.copy()
                    v._recompute_stability()
                    print(f"[{v.age:.2f}] ✅ Candidate committed (stability improved -> {v.stability:.4f})")
        timeline_stability.append(v.stability)
        timeline_energy.append(v.absorbed_energy)

        # optional external reversal injection
        if inject_reversal_at is not None and i == inject_reversal_at:
            print(f"[{v.age:.2f}] ⚡ External reversal requested")
            cand = v.fold_backward(steps=12, non_destructive=False)
            if cand:
                # commit already done inside non_destructive=False branch
                print(f"[{v.age:.2f}] 🔁 Reversal committed")

    # Summary and visualization
    print("\n--- VIBRANE SUMMARY ---")
    print(f"Vibrane ID: {v.id}")
    print(f"Age: {v.age:.2f}")
    print(f"Final Stability: {v.stability:.4f}")
    print(f"Absorbed Energy: {v.absorbed_energy:.3f}")
    print(f"Accepted Glyphs: {timeline_coherence_accepts}/{steps}")

    # plot stability and energy
    fig, ax1 = plt.subplots(figsize=(10,4))
    ax1.plot(timeline_stability, label="stability", linewidth=2)
    ax1.set_ylabel("stability")
    ax1.set_ylim(0,1)
    ax2 = ax1.twinx()
    ax2.plot(timeline_energy, label="absorbed_energy", color="orange", linewidth=1)
    ax2.set_ylabel("absorbed_energy")
    ax1.set_xlabel("steps")
    ax1.grid(alpha=0.25)
    fig.suptitle(f"Vibrane evolution (id={v.id})")
    ax1.legend(loc="upper left")
    ax2.legend(loc="upper right")
    outname = "vibrane_prototype.png"
    plt.savefig(outname)
    print(f"📸 Saved plot to {outname}")

    return v, timeline_stability, timeline_energy

# Run simulation
v, stab, energy = run_vibrane_simulation(steps=80, inject_reversal_at=50)

# expose objects for user inspection
v, stab[:10], energy[:10]
