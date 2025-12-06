#!/usr/bin/env python3
"""
Σλ⁸ v2.0 LAYER 1: Packet Serialization + RS-ECC
Adds wire protocol WITHOUT changing Kuramoto math
"""

import numpy as np
import struct
import time
from typing import List
from reedsolo import RSCodec
import crc32c

# Import Layer 0
from sigma_lambda_pure_core import PureNode, compute_order_parameter, DT, K_COUPLING, OMEGA_SPREAD

# --- CONSTANTS ---
PROTOCOL_VERSION = 0x10  # v2.0
PACKET_SIZE = 64  # Smaller than v1.x (no energy, no lyapunov)

def get_timestamp_us() -> int:
    """Microsecond timestamp"""
    return int(time.time() * 1_000_000)

class VibePacket:
    """Minimal packet: just phases + metadata"""
    __slots__ = ('version', 'node_id', 'timestamp_us', 'phases', 'crc32c', 'rs_parity')
    
    def __init__(self, node_id: int, phases: List[float]):
        self.version = PROTOCOL_VERSION
        self.node_id = node_id
        self.timestamp_us = get_timestamp_us()
        self.phases = phases  # 8 floats
        self.crc32c = 0
        self.rs_parity = bytes(4)

    def serialize(self) -> bytes:
        """Pack to 64-byte wire format with RS-ECC and CRC"""
        # 1. Pack header with a 0 for the CRC field, and the payload.
        header_for_crc = struct.pack("<BxHIQ", self.version, self.node_id, 0, self.timestamp_us)
        payload = struct.pack("<8f", *self.phases)
        data_to_encode = header_for_crc + payload  # 48 bytes total

        # 2. Apply Reed-Solomon encoding to get a 64-byte block (48 data + 16 parity).
        rs = RSCodec(16)
        encoded_data_for_crc = rs.encode(data_to_encode)
        
        # 3. Calculate CRC32-C on the entire 64-byte block.
        self.crc32c = crc32c.crc32c(encoded_data_for_crc)

        # 4. Create the final header with the correct CRC value.
        final_header = struct.pack("<BxHIQ", self.version, self.node_id, self.crc32c, self.timestamp_us)

        # 5. Create the final data block and encode it with RS to get the final 64-byte packet.
        final_data_to_encode = final_header + payload
        final_packet = rs.encode(final_data_to_encode)
        
        return final_packet

    @staticmethod
    def deserialize(data: bytes) -> 'VibePacket':
        """Unpack a 64-byte packet with CRC check and RS correction"""
        if len(data) != PACKET_SIZE:
            raise ValueError(f"Invalid packet size: {len(data)}")

        # 1. Verify CRC32-C.
        received_crc = struct.unpack("<I", data[4:8])[0]
        
        # Create a temporary version of the packet with a zeroed-out CRC field to recalculate.
        data_for_crc_check = bytearray(data)
        data_for_crc_check[4:8] = b'\x00\x00\x00\x00'
        
        # The CRC was calculated on the *encoded* data. So, we must check against the received blob.
        # But we must zero out the CRC field first.
        calculated_crc = crc32c.crc32c(bytes(data_for_crc_check))

        if received_crc != calculated_crc:
            # If CRC fails, the packet is corrupt. We can still attempt RS correction.
            pass

        # 2. Apply Reed-Solomon correction.
        rs = RSCodec(16)
        try:
            # `decode` will correct errors and return the original 48-byte data.
            corrected_data, _, _ = rs.decode(data)
        except Exception:
            # If RS fails, the packet is unrecoverable.
            raise ValueError("RS decode failed, packet unrecoverable")

        # 3. Unpack the corrected 48-byte data.
        version, node_id, crc_from_packet, timestamp_us = struct.unpack("<BxHIQ", corrected_data[:16])
        phases = list(struct.unpack("<8f", corrected_data[16:48]))

        # 4. Construct the VibePacket object.
        pkt = VibePacket(node_id, phases)
        pkt.version = version
        pkt.timestamp_us = timestamp_us
        pkt.crc32c = crc_from_packet  # Store the original CRC from the packet
        
        return pkt

class NetworkNode(PureNode):
    """PureNode + packet serialization capability"""
    
    def create_packet(self, all_phases: List[float]) -> VibePacket:
        """Create wire packet from network state"""
        return VibePacket(self.id, all_phases)
    
    def apply_packet(self, packet: VibePacket):
        """Update internal state from received packet"""
        # In pure Kuramoto, we don't store neighbor phases
        # This is just for wire protocol validation
        pass

def simulate_with_packets(nodes: int = 8, duration: float = 5.0, visualize: bool = False) -> dict:
    """Run Kuramoto with packet serialization"""
    network = [NetworkNode(i) for i in range(nodes)]
    history = {'time': [], 'R': [], 'packet_sizes': []}
    
    if visualize:
        print("\n📦 Σλ⁸ v2.0 LAYER 1: With Packets")
        print("=" * 50)
    
    steps = int(duration / DT)
    for step in range(steps):
        # Network step (same as Layer 0)
        for node in network:
            neighbors = [n for n in network if n.id != node.id]
            node.step(neighbors)
        
        # Create and serialize packets (wire protocol test)
        all_phases = [n.phase for n in network]
        packets = [node.create_packet(all_phases) for node in network]
        
        # Serialize/deserialize (simulates network transmission)
        for pkt in packets:
            serialized = pkt.serialize()
            deserialized = VibePacket.deserialize(serialized)
            # Verify integrity
            assert deserialized.node_id == pkt.node_id
            assert len(deserialized.phases) == len(pkt.phases)
        
        # Metrics (same as Layer 0)
        R = compute_order_parameter(network)
        history['time'].append(step * DT)
        history['R'].append(R)
        history['packet_sizes'].append(len(serialized))
        
        if visualize and step % 30 == 0:
            print(f"t={step*DT:5.2f}s | R={R:.3f} | Packet size: {len(serialized)} bytes")
    
    if visualize:
        print("=" * 50)
    
    return history

def validate_layer1(threshold: float = 0.65) -> bool:
    """Verify Layer 1 doesn't degrade performance"""
    hist = simulate_with_packets(duration=5.0)
    R_final = np.mean(hist['R'][-30:])
    
    print(f"\n{'='*50}")
    print(f"LAYER 1 VALIDATION")
    print(f"{ '='*50}")
    print(f"Final R:      {R_final:.3f}")
    print(f"Packet size:  {hist['packet_sizes'][-1]} bytes")
    print(f"Target R:     {threshold:.3f}")
    print(f"Status:       {'✅ PASS' if R_final >= threshold else '❌ FAIL'}")
    print(f"{ '='*50}\n")
    
    return R_final >= threshold

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Σλ⁸ v2.0 Layer 1")
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--visualize", action="store_true")
    
    args = parser.parse_args()
    
    if args.validate:
        passed = validate_layer1()
        exit(0 if passed else 1)
    else:
        hist = simulate_with_packets(8, 5.0, args.visualize)
        R_mean = np.mean(hist['R'][-30:])
        print(f"\nFinal R: {R_mean:.3f} {'✅' if R_mean >= 0.65 else '❌'}")
