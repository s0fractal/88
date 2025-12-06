#!/bin/bash
#
# Σλ⁸ v2.0 - Full Validation Suite
# Runs validation for all layers in sequence.
# Exits immediately if any layer fails.
#

set -e

echo "🌀 Σλ⁸ v2.0 Full Stack Validation"
echo "==================================="

# --- Layer 0: Pure Kuramoto Core ---
echo "\n[1/5] Validating LAYER 0: Pure Core..."
python3 src/sigma_lambda_pure_core.py --validate

# --- Layer 1: Packet Serialization ---
echo "\n[2/5] Validating LAYER 1: Packets + RS-ECC..."
python3 src/sigma_lambda_layer1.py --validate

# --- Layer 2: Fractal Tape DAG ---
echo "\n[3/5] Validating LAYER 2: Fractal Tape..."
python3 src/sigma_lambda_layer2.py --validate

# --- Layer 3: Lightweight Monitoring ---
echo "\n[4/5] Validating LAYER 3: Monitoring..."
python3 src/sigma_lambda_layer3.py --validate

# --- Layer 4: WebSocket Dashboard ---
echo "\n[5/5] Validating LAYER 4: Dashboard..."
python3 src/sigma_lambda_layer4.py --validate

# --- Layer 5: Byzantine Tolerance ---
echo "\n[6/6] Validating LAYER 5: Byzantine Tolerance..."
python3 src/sigma_lambda_layer5.py --validate


echo "\n==================================="
echo "✅ ALL LAYERS VALIDATED SUCCESSFULLY"
echo "==================================="