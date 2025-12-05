#!/usr/bin/env python3
"""
Σλ⁸-Packet-Debugger: Hexdump corrupted packets
"""

import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import src.synth_field as sf
import numpy as np

def debug_packet():
    """Create, corrupt, and dump packet structure"""
    pkt = sf.VibePacket(42, [{'phase': 1.23456, 'energy': 0.789}] * 8)
    
    print("🔍 Original packet:")
    print(f"   node_id: {pkt.node_id}")
    print(f"   timestamp: {pkt.timestamp} cs")
    print(f"   lyapunov: {pkt.lyapunov}")
    print(f"   dag_root: {pkt.dag_root}")
    print(f"   atom[0]: phase={pkt.atoms[0]['phase']:.6f}, energy={pkt.atoms[0]['energy']:.6f}")
    
    # Serialize
    data = pkt.serialize()
    print(f"📦 Serialized: {len(data)} bytes")
    print(f"   Hex: {data[:24].hex()}...{data[-8:].hex()}")
    
    # Corrupt 4 bytes
    corrupted = bytearray(data)
    corrupted[30:34] = b'\xDE\xAD\xBE\xEF'
    print(f"💥 Corrupted @30-33: {corrupted[30:34].hex()}")
    
    # Recover
    try:
        recovered = sf.VibePacket.deserialize(bytes(corrupted))
        print(f"✅ Recovered: atom[0].phase={recovered.atoms[0]['phase']:.6f}")
        # Verify node_id and timestamp to ensure full packet recovery
        print(f"   node_id: {recovered.node_id}")
        print(f"   timestamp: {recovered.timestamp} cs")
        print(f"   lyapunov: {recovered.lyapunov}")
        print(f"   dag_root: {recovered.dag_root}")

    except Exception as e:
        print(f"❌ Recovery failed: {e}")

if __name__ == "__main__":
    debug_packet()
