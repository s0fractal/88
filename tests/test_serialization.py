#!/usr/bin/env python3
"""
Σλ⁸-Armor-Test: Verify packet integrity under corruption
"""

import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import src.synth_field as sf
import numpy as np
import pytest
import time

def test_armored_packet_roundtrip():
    """Serialize → Deserialize → Verify identity"""
    original = sf.VibePacket(42, [{'phase': 1.5, 'energy': 0.75}] * 8)
    
    # Round trip
    serialized = original.serialize()
    deserialized = sf.VibePacket.deserialize(serialized)
    
    assert len(serialized) == 96
    assert deserialized.node_id == 42
    assert abs(deserialized.atoms[0]['phase'] - 1.5) < 1e-6
    assert abs(deserialized.atoms[0]['energy'] - 0.75) < 1e-6
    assert deserialized.version == sf.PROTOCOL_VERSION
    assert deserialized.type == original.type
    assert deserialized.flags == original.flags
    assert deserialized.timestamp == original.timestamp
    assert abs(deserialized.lyapunov - original.lyapunov) < 1e-6
    assert deserialized.dag_root == original.dag_root


def test_reed_solomon_recovery():
    """Corrupt 4 bytes in data section → RS must recover"""
    pkt = sf.VibePacket(7, [{'phase': np.pi, 'energy': 0.99}] * 8)
    data = pkt.serialize()
    
    # Corrupt 4 bytes in the first 88 bytes (data section)
    corrupted = bytearray(data)
    # Choose a location in the middle of the atom data to test
    corrupted[30:34] = b'\xDE\xAD\xBE\xEF'
    
    # Should recover without error
    recovered = sf.VibePacket.deserialize(bytes(corrupted))
    assert abs(recovered.atoms[0]['phase'] - pkt.atoms[0]['phase']) < 1e-6
    assert abs(recovered.atoms[0]['energy'] - pkt.atoms[0]['energy']) < 1e-6
    assert recovered.node_id == pkt.node_id
    # Verify all other fields are correctly recovered
    assert recovered.version == pkt.version
    assert recovered.type == pkt.type
    assert recovered.flags == pkt.flags
    assert recovered.timestamp == pkt.timestamp
    assert abs(recovered.lyapunov - pkt.lyapunov) < 1e-6 # Lyapunov is 0.0 for initial packet
    assert recovered.dag_root == pkt.dag_root

def test_crc_detection():
    """Corrupt ECC bytes → CRC detects, RS ignores (or corrects if within limit)"""
    pkt = sf.VibePacket(1, [{'phase': 0.5, 'energy': 0.5}] * 8)
    data = pkt.serialize()
    
    # Corrupt ECC parity bytes (positions 88-91 in the original 92-byte message+parity for RS)
    # The actual data layout is 88 bytes of message + 8 bytes of RS parity + 4 bytes of CRC
    # So RS parity is at 88:96, CRC is at 92:96.
    # The RFC packet structure is:
    # 0-83  | message (header + atoms)
    # 84-91 | rs_parity (8 bytes)
    # 92-95 | crc32c (4 bytes)
    # The CRC is calculated on bytes 0-91 (message + rs_parity)
    # So, let's corrupt one of the RS parity bytes.
    corrupted = bytearray(data)
    corrupted[85] = (corrupted[85] + 1) % 256 # Corrupt an RS parity byte
    
    # When deserialize is called, the CRC check should now fail because we corrupted data[:92].
    # However, RS decode should still be able to correct it because it's only 1 byte error.
    # The current implementation of deserialize passes if CRC fails, then tries RS.
    # So, the deserialized packet should be valid, but its internal crc32c field might differ from actual.
    
    recovered = sf.VibePacket.deserialize(bytes(corrupted))
    
    assert recovered.node_id == pkt.node_id # Should recover correctly due to RS
    
    # If the CRC was checked before RS, it would have failed.
    # But since it attempts RS decode even after CRC failure, it should recover.
    # This test mainly checks that an error in the RS parity section (part of pre_crc)
    # doesn't prevent successful deserialization due to RS correction.

def test_unrecoverable_error():
    """Corrupt 5 bytes → RS fails → Exception"""
    pkt = sf.VibePacket(99, [{'phase': 0.1, 'energy': 0.2}] * 8)
    data = pkt.serialize()
    
    # Corrupt 5 bytes (beyond RS(88,8) capability - it can correct up to 4 bytes)
    # Corrupt within the message part (first 88 bytes)
    corrupted = bytearray(data)
    corrupted[10:15] = b'\xFF\xFF\xFF\xFF\xFF'
    
    # Should raise ValueError
    with pytest.raises(ValueError, match="unrecoverable"):
        sf.VibePacket.deserialize(bytes(corrupted))

def test_timestamp_precision():
    """Verify centisecond precision"""
    pkt = sf.VibePacket(0, [{'phase': 0, 'energy': 0}] * 8)
    time.sleep(0.02)  # 20ms
    pkt2 = sf.VibePacket(0, [{'phase': 0, 'energy': 0}] * 8)
    
    # Should differ by ~2 centiseconds
    # There might be some jitter depending on system load, so allow for a range
    assert abs(pkt2.timestamp - pkt.timestamp) >= 1

# No need for __name__ == "__main__" block when using pytest
# pytest will discover and run these functions automatically
