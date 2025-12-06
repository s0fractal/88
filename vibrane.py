import numpy as np
import matplotlib.pyplot as plt
from dataclasses import dataclass, field
from typing import List, Optional
import uuid

# --- CONFIGURATION ---
DT = 0.1
COHERENCE_THRESHOLD = 0.7
ENERGY_BUDGET = 10.0  # Максимальна ємність мембрани
DAMPING_FACTOR = 0.05 # Коефіцієнт "забування" шуму при згортці

@dataclass
class Glyph:
    """Квант інформації / Хвильовий пакет"""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    phase: float = 0.0       # 0..2PI
    energy: float = 1.0      # Амплітуда
    content: str = "RAW"     # Семантика
    timestamp: float = 0.0

class Vibrane:
    """
    Інформаційна мембрана.
    Акумулює стан, фільтрує шум, кристалізує історію.
    """
    def __init__(self):
        self.id = str(uuid.uuid4())[:8]
        self.state_vector = np.zeros(8) # Вектор стану (Октупль)
        self.history: List[np.ndarray] = [] # "Сирий" лог для згортки
        self.age = 0.0
        self.stability = 0.0 # Метрика "спокою"
        
    def coherence_check(self, glyph: Glyph) -> float:
        """
        Перевіряє, чи резонує гліф з поточним станом мембрани.
        Повертає 0.0 - 1.0
        """
        # Спрощена модель: порівнюємо фазу гліфа з "середньою фазою" мембрани
        # (в реальності тут має бути тензорний добуток)
        membrane_phase = np.angle(np.mean(np.exp(1j * self.state_vector)))
        phase_diff = np.abs(glyph.phase - membrane_phase)
        
        # Чим ближче фази, тим вища когерентність
        # cos(0) = 1, cos(PI) = -1. Нормалізуємо до 0..1
        coherence = (np.cos(phase_diff) + 1) / 2
        return coherence

    def absorb(self, glyph: Glyph) -> bool:
        """
        Спроба інкорпорувати гліф.
        """
        c = self.coherence_check(glyph)
        
        if c >= COHERENCE_THRESHOLD:
            # [1] RESONANCE: Мембрана приймає гліф
            # Векторне додавання з вагою енергії
            impact_vector = np.full(8, glyph.phase) # Спрощено: гліф впливає на весь спектр
            # Зміщуємо стан в сторону гліфа
            self.state_vector += np.sin(impact_vector - self.state_vector) * glyph.energy * 0.1
            
            # Записуємо в історію для майбутньої згортки
            self.history.append(self.state_vector.copy())
            print(f"[{self.age:.1f}] 🟢 ABSORBED: Glyph {glyph.id} (C={c:.2f}) -> Energy Integrated")
            return True
        else:
            # [0] REJECTION: Відбиття
            print(f"[{self.age:.1f}] 🛡️ REJECTED: Glyph {glyph.id} (C={c:.2f}) -> Noise Filtered")
            return False

    def fold_backward(self, steps: int = 5):
        """
        Операція "Омолодження / Кристалізації".
        Проходимо по історії назад і згладжуємо флуктуації.
        Це зменшує ентропію пам'яті.
        """
        if len(self.history) < steps: return

        print(f"[{self.age:.1f}] 🌀 FOLDING BACKWARD... (Smoothing History)")
        
        # Беремо вікно історії
        window = np.array(self.history[-steps:])
        
        # 1. Видалення викидів (Outlier Removal)
        mean_vec = np.mean(window, axis=0)
        
        # 2. Згладжування (Smoothing)
        # Кожен попередній крок підтягується до середнього значення майбутнього
        # Це "переписування історії" заради стабільності
        for i in range(steps):
            idx = -(i + 1)
            # Формула згортки: Old = Old * (1-k) + Mean * k
            self.history[idx] = self.history[idx] * (1 - DAMPING_FACTOR) + mean_vec * DAMPING_FACTOR

        # 3. Оновлення поточного стану на основі "виправленого" минулого
        self.state_vector = self.history[-1]
        
        # Перерахунок стабільності (обернено пропорційно дисперсії)
        variance = np.var(window)
        self.stability = 1.0 / (1.0 + variance)
        print(f"      ↳ Stability: {self.stability:.4f} | Entropy reduced.")

    def tick(self):
        self.age += DT
        # Природне затухання (ентропія часу)
        # self.state_vector *= 0.99 

# --- SIMULATION ---

def run_vibrane_simulation():
    print("🌊 Σλ⁸ VIBRANE PROTOCOL INITIATED")
    print("-----------------------------------")
    
    v = Vibrane()
    
    # 1. Phase: Chaotic Bombardment
    # Генеруємо потік випадкових гліфів
    for i in range(15):
        v.tick()
        
        # Випадковий гліф
        g = Glyph(phase=np.random.uniform(0, 2*np.pi), energy=np.random.uniform(0.5, 1.0))
        
        accepted = v.absorb(g)
        
        # Кожні 5 кроків робимо згортку (Fold)
        if i > 0 and i % 5 == 0:
            v.fold_backward(steps=5)
            
    print("\n--- STATUS REPORT ---")
    print(f"Vibrane ID: {v.id}")
    print(f"Age: {v.age:.1f}")
    print(f"Final Stability: {v.stability:.4f}")
    print(f"State Vector (Avg Phase): {np.mean(v.state_vector):.2f}")

    # Візуалізація історії
    if v.history:
        hist_arr = np.array(v.history)
        plt.figure(figsize=(10, 4))
        plt.plot(hist_arr[:, 0], label="Atom 1 Phase") # Дивимось тільки на 1-й атом
        plt.title(f"Vibrane Crystallization (Stability: {v.stability:.2f})")
        plt.xlabel("Time (Events)")
        plt.ylabel("Phase")
        plt.grid(True, alpha=0.3)
        plt.legend()
        plt.savefig("vibrane_fold.png")
        print("📸 Visualization saved to vibrane_fold.png")

if __name__ == "__main__":
    run_vibrane_simulation()