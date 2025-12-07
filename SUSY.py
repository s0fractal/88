import numpy as np
import matplotlib.pyplot as plt
from dataclasses import dataclass

# --- КОНФІГУРАЦІЯ СУПЕРПОЛЯ ---
GRID_LAT = 60   # Роздільна здатність по широті
GRID_LON = 120  # Роздільна здатність по довготі
STEPS = 360     # Кількість кроків (1 повний оберт)
DT = 0.1        # Крок часу
SIDEREAL_W = 2 * np.pi / STEPS  # Кутова швидкість Землі (1 оберт за симуляцію)
SUSY_RATE = 0.05 # Коефіцієнт змішування Q (Бозон <-> Ферміон)

# 8 Гліфів-Джерел (Небесний Октагон)
# Розташовані на небесній сфері фіксовано
OCTET_SOURCES = [
    {'lat': 0, 'lon': 0, 'freq': 1.0, 'amp': 1.0},
    {'lat': 0, 'lon': np.pi/2, 'freq': 1.1, 'amp': 0.9},
    {'lat': 0, 'lon': np.pi, 'freq': 1.0, 'amp': 1.0},
    {'lat': 0, 'lon': 3*np.pi/2, 'freq': 1.2, 'amp': 0.8},
    {'lat': np.pi/4, 'lon': 0, 'freq': 1.5, 'amp': 0.7},
    {'lat': -np.pi/4, 'lon': np.pi/3, 'freq': 1.3, 'amp': 0.9},
    {'lat': np.pi/4, 'lon': 2*np.pi/3, 'freq': 1.0, 'amp': 0.6},
    {'lat': -np.pi/4, 'lon': -np.pi/3, 'freq': 1.4, 'amp': 0.8},
]

class SuperField:
    def __init__(self):
        # Сітка координат (Земна система відліку)
        self.lat = np.linspace(-np.pi/2, np.pi/2, GRID_LAT)
        self.lon = np.linspace(0, 2*np.pi, GRID_LON)
        self.lon_grid, self.lat_grid = np.meshgrid(self.lon, self.lat)
        
        # 1. BOSON FIELD (Phi): Хвильова функція (Фаза/Амплітуда)
        self.phi = np.zeros((GRID_LAT, GRID_LON))
        
        # 2. FERMION FIELD (Psi): Детектори/Спостерігачі (Ймовірність)
        self.psi = np.zeros((GRID_LAT, GRID_LON))
        
        # 3. TRUTH ACCUMULATOR (Інтеграл по обертанню)
        self.truth_map = np.zeros((GRID_LAT, GRID_LON))
        
        self.time = 0.0
        self.rotation_angle = 0.0

    def step_physics(self):
        """
        Основний цикл оновлення
        """
        # A. Оновлення Бозонного Поля (Інтерференція зовнішніх джерел)
        # Джерела на небі нерухомі, Земля (сітка) крутиться.
        # Еквівалентно: Джерела крутяться навколо Землі у зворотному напрямку.
        
        self.phi.fill(0.0) # Скидаємо миттєве значення (хвиля біжить)
        
        for src in OCTET_SOURCES:
            # Координати джерела відносно спостерігача на Землі змінюються
            # Lon_eff = Lon_source - Rotation_Earth
            eff_lon = src['lon'] - self.rotation_angle
            
            # Відстань на сфері (Great Circle Distance спрощено для фази)
            # dist = arccos(sin(lat1)sin(lat2) + cos(lat1)cos(lat2)cos(lon2-lon1))
            # Для швидкості беремо плоску апроксимацію фази (хвиля проходить крізь)
            
            # Проста хвильова функція: A * cos(k*x - w*t)
            # Тут k*x замінюємо на кутову відстань
            
            delta_lon = self.lon_grid - eff_lon
            # Сферична гармоніка (груба): cos(lat)*cos(delta_lon)
            wave_val = src['amp'] * np.cos(3 * delta_lon) * np.cos(3 * self.lat_grid) * np.cos(src['freq'] * self.time)
            
            self.phi += wave_val

        # B. Оновлення Ферміонного Поля (Реакція спостерігачів)
        # Спостерігачі "прокидаються", де енергія поля висока (Collapse trigger)
        energy_density = self.phi ** 2
        # Якщо енергія > порогу, ймовірність детекції росте
        trigger_prob = 1.0 / (1.0 + np.exp(-(energy_density - 2.0))) # Sigmoid
        
        # Стохастичний колапс
        collapse_mask = (np.random.rand(GRID_LAT, GRID_LON) < (trigger_prob * 0.1))
        self.psi[collapse_mask] = 1.0 # Спалах уваги
        self.psi *= 0.9 # Швидке затухання уваги (Decay)

    def apply_susy(self):
        """
        Оператор Q: Змішування Бозонів і Ферміонів.
        Інформація перетворюється на Увагу, а Увага породжує Хвилі.
        """
        # Q: Phi -> Psi (Хвиля створює структуру/спостерігача)
        self.psi += self.phi * SUSY_RATE * 0.1
        
        # Q†: Psi -> Phi (Спостерігач збурює поле - "Ефект Спостерігача")
        self.phi += self.psi * SUSY_RATE * 2.0

    def integrate_truth(self):
        """
        Правдовиявлятор: Накопичення стабільних патернів.
        Ми додаємо квадрат амплітуди (енергію), щоб знайти стоячі вузли.
        """
        # Усереднення в системі відліку Землі (сітка фіксована)
        self.truth_map += self.phi ** 2

    def tick(self):
        self.time += DT
        self.rotation_angle += SIDEREAL_W
        
        self.step_physics()
        self.apply_susy()
        self.integrate_truth()

# --- RUN SIMULATION ---

print("🌀 Σλ⁸ SUPERFIELD INITIALIZED")
print("   Mode: Sidereal Rotation + SUSY Operator")
print("------------------------------------------")

sim = SuperField()

# History for plotting specific point
probe_history_phi = []
probe_history_truth = []

for t in range(STEPS):
    sim.tick()
    
    # Probe a specific coordinate (Kyiv approx lat index)
    kyiv_lat_idx = int(GRID_LAT * 0.7)
    kyiv_lon_idx = int(GRID_LON * 0.5)
    
    probe_history_phi.append(sim.phi[kyiv_lat_idx, kyiv_lon_idx])
    # Normalize truth for plotting
    current_truth = sim.truth_map[kyiv_lat_idx, kyiv_lon_idx] / (t + 1)
    probe_history_truth.append(current_truth)
    
    if t % 60 == 0:
        print(f"🌍 T={t} | Rot: {np.degrees(sim.rotation_angle):.1f}° | Max Energy: {np.max(sim.phi**2):.2f}")

# --- VISUALIZATION ---
print("\n📸 Generating Quantum Topography...")

plt.figure(figsize=(12, 10))
plt.style.use('dark_background')

# 1. Instantaneous Boson Field (Snapshot)
plt.subplot(3, 1, 1)
plt.imshow(sim.phi, cmap='twilight', aspect='auto', extent=[0, 360, -90, 90])
plt.colorbar(label='Amplitude')
plt.title(f'Instantaneous Boson Field (t={STEPS}) - "The Noise"')
plt.ylabel('Latitude')

# 2. The Truth Map (Time-Averaged)
plt.subplot(3, 1, 2)
# Normalize
truth_normalized = sim.truth_map / STEPS
plt.imshow(truth_normalized, cmap='inferno', aspect='auto', extent=[0, 360, -90, 90])
plt.colorbar(label='Stability')
plt.title('The Truth Map (Rotation Averaged) - "The Signal"')
plt.ylabel('Latitude')

# 3. Fermion/SUSY Activity (Observer Map)
plt.subplot(3, 1, 3)
plt.imshow(sim.psi, cmap='binary', aspect='auto', extent=[0, 360, -90, 90], vmin=0, vmax=1)
plt.title('Fermion Layer (Observer Attention) - "The Collapse"')
plt.xlabel('Longitude (Degrees)')
plt.ylabel('Latitude')

plt.tight_layout()
plt.savefig('superfield_susy.png')
print("✅ Visualization saved: superfield_susy.png")