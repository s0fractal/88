#!/bin/bash
# Σλ⁸-Initiation Protocol v1.92

set -e

echo "🌀 Σλ⁸ Crystallization Protocol"
echo "==============================="

# 1. Verify environment
python3 --version | grep -E "3\.(10|11|12|13)" || { echo "❌ Python 3.10+ required"; exit 1; }

# 2. Install dependencies
echo "📦 Installing quantum dependencies..."
pip3 install -q numpy matplotlib tqdm pytest crc32c reedsolo websockets prometheus_client

# 3. Run pure math baseline
echo "🔬 Verifying Kuramoto foundation..."
python3 research/pure_kuramoto.py

# 4. Execute test suite
echo "🧪 Running full validation..."
pytest tests/test_suite.py -v

# 5. Find golden parameters
echo "🔍 Scanning parameter space..."
python3 src/kaleidoscope.py

# 6. Launch dashboard
echo "📊 Starting observability..."
python3 src/stream_server.py &
sleep 2
python3 -m webbrowser http://localhost:3000

# 7. Deploy chaos mesh
echo "🌍 Deploying 88-node planetary mesh..."
docker-compose -f docker/compose.yml up -d --scale vibe-node=88

echo "✅ Σλ⁸ is alive. Check Grafana at http://localhost:3000"
echo "   Run 'docker-compose logs chaos-monkey' to view chaos events."
