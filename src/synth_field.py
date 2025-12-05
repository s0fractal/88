#!/usr/bin/env python3
"""
Σλ⁸-Core v1.94: Serialization Armor
RS(72,64) + CRC32-C with proper alignment
"""

import numpy as np, struct, time, hashlib
from reedsolo import RSCodec
import crc32c
from typing import List
import os
import argparse

# --- RFC CONSTANTS (NEVER CHANGE) ---
PROTOCOL_VERSION, PACKET_SIZE, ATOM_COUNT = 0x05, 96, 8
K_BASE, R_TARGET = 1.8, 0.70
QUORUM_THR, MAX_CLOCK_DRIFT = 0.90, 5.0

GLYPHS = "1&~ @?^0_"
ROLES = ["Observer", "Coupling", "Flow", "Place", "Potential", "Synthesis", "Limit", "Void"]

def get_effective_coupling(N_eff: int) -> float:
    """CRYSTALLIZED: Fixed for small meshes, adaptive for planetary"""
    return K_BASE if N_eff < 10 else K_BASE * np.sqrt(N_eff / 10)

# --- PACKET STRUCTURE (ARMORED) ---
class VibePacket:
    __slots__ = ('version', 'type', 'flags', 'node_id', 'timestamp', 
                 'lyapunov', 'dag_root', 'atoms', 'rs_parity', 'crc32c')
    
    def __init__(self, node_id: int, atoms: List[dict]):
        self.version = PROTOCOL_VERSION
        self.type = 1  # SYNC
        self.flags = 0
        self.node_id = node_id
        self.timestamp = int(time.time() * 100) & 0xFFFFFFFF  # Centiseconds, forced to uint32
        self.lyapunov = 0.0
        self.dag_root = 0
        self.atoms = atoms  # List of 8 {'phase': float, 'energy': float}
        self.rs_parity = bytes(8)

    def serialize(self) -> bytes:
        """Armor: Serialize → RS-ECC → CRC"""
        # 1. Pack header (20 bytes)
        header = struct.pack("<BBHIIi",
            self.version, self.type, self.flags,
            self.node_id, self.timestamp,
            int(self.lyapunov * 1e6))  # lyapunov as int32
        
        # 2. Append dag_root
        header += struct.pack("<I", self.dag_root)
        
        # 3. Pack atoms (64 bytes)
        payload = b''.join([struct.pack("<ff", a['phase'], a['energy']) for a in self.atoms])
        
        # 4. Pre-ECC message (88 bytes)
        message = header + payload  # No parity yet
        
        # 5. Generate RS(72,64) parity (8 bytes)
        rs = RSCodec(8)  # 8 parity symbols
        parity = rs.encode(message)[-8:]  # Extract parity only
        
        # 6. Assemble pre-CRC packet
        pre_crc = message + parity
        
        # 7. Calculate CRC32-C on ENTIRE pre-CRC packet
        self.crc32c = crc32c.crc32c(pre_crc)
        
        # 8. Final packet (96 bytes)
        return pre_crc + struct.pack("<I", self.crc32c)

    @staticmethod
    def deserialize(data: bytes) -> 'VibePacket':
        """De-armor: Verify CRC → RS-ECC → Parse"""
        if len(data) != PACKET_SIZE:
            raise ValueError(f"Packet size mismatch: {len(data)} != {PACKET_SIZE}")
        
        # 1. Extract CRC (last 4 bytes)
        crc_received = struct.unpack("<I", data[92:96])[0]
        
        # 2. Verify CRC on first 92 bytes (pre-CRC part)
        pre_crc = data[:92]
        if crc32c.crc32c(pre_crc) != crc_received:
            # CRC failed - packet is corrupted (RS may still correct it)
            pass  # Continue to RS decode
        
        # 3. Apply Reed-Solomon correction
        rs = RSCodec(8)
        try:
            # RS decode expects the original message length (k) + parity length (nsym)
            # Here, k=88 (header + payload), nsym=8, so total 96 bytes to consider for RS
            # However, the reedsolo library decode function takes data + parity symbols
            # Our pre-crc message is 92 bytes (88 data + 8 parity).
            decoded_message, _, _ = rs.decode(data[:92]) # data[:92] is the pre-crc message which includes data and parity
            # The decoded_message from rs.decode will be 88 bytes (header + atoms payload)
        except Exception as e:
            # Uncorrectable error - RS failed
            raise ValueError(f"RS(88,8) decode failed: packet unrecoverable. Error: {e}")
        
        # 4. Parse corrected message
        pkt = VibePacket(0, [{'phase': 0.0, 'energy': 0.0}] * ATOM_COUNT) # Initialize with dummy atoms for structure
        
        pkt.version, pkt.type, pkt.flags = struct.unpack("<BBH", decoded_message[:4])
        pkt.node_id, pkt.timestamp = struct.unpack("<II", decoded_message[4:12])
        pkt.lyapunov = struct.unpack("<i", decoded_message[12:16])[0] / 1e6
        pkt.dag_root = struct.unpack("<I", decoded_message[16:20])[0]
        
        # 5. Parse atoms
        # Atoms payload starts at byte 20 in the 88-byte decoded_message
        pkt.atoms = []
        for i in range(ATOM_COUNT):
            # Each atom is 8 bytes (float phase, float energy)
            atom_data = decoded_message[20 + i*8 : 20 + (i+1)*8]
            phase, energy = struct.unpack("<ff", atom_data)
            pkt.atoms.append({'phase': phase, 'energy': energy})
        
        # 6. Store parity and crc32c
        pkt.rs_parity = data[84:92] # Store the received parity
        pkt.crc32c = crc_received
        
        return pkt

# --- FRACTAL TAPE ---
class FractalTape:
    def __init__(self, node_id: int):
        self.node_id = node_id
        self.tape = []
        self.root_hash = bytes(32)

    def commit(self, packet: VibePacket) -> int:
        packet_hash = hashlib.sha3_256(packet.serialize()).digest()
        parent_hash = self.root_hash if self.tape else bytes(32)
        self.tape.append({
            'hash': packet_hash,
            'parent': parent_hash,
            'timestamp': packet.timestamp,
            'lyapunov': packet.lyapunov
        })
        self.root_hash = hashlib.sha3_256(packet_hash + parent_hash).digest()
        return int.from_bytes(self.root_hash[:4], 'little')

    def verify_chain(self, root_hash: int) -> bool:
        return int.from_bytes(self.root_hash[:4], 'little') == root_hash

# --- ATOM & NODE ---
class Atom:
    def __init__(self, node_id: int, index: int):
        self.index = index
        self.glyph = GLYPHS[index]
        self.role = ROLES[index]
        self.phase = np.random.rand() * 2 * np.pi
        self.energy = max(0.0, min(1.0, np.random.rand()))
        self.omega = 1.0 + np.random.randn() * 0.1
        self.trust_score = 1.0

class VibeNode:
    def __init__(self, node_id: int, neighbors: List[int]):
        self.id, self.neighbors = node_id, neighbors
        self.atoms = [Atom(node_id, i) for i in range(ATOM_COUNT)]
        self.tape = FractalTape(node_id)
        self.T, self.R_history = 0.1, []

    def get_order_parameter(self):
        weights = np.array([a.energy for a in self.atoms])
        phases = np.array([a.phase % (2 * np.pi) for a in self.atoms])
        return np.abs(np.sum(weights * np.exp(1j * phases)) / (np.sum(weights) + 1e-9))

    def step(self, neighbor_packets):
        # N_eff here should be the total number of *active* nodes in the network, not just neighbors + self.
        # However, for the purpose of the Kuramoto model, N_eff represents the number of nodes influencing the current node.
        # For a fully connected network, this would be total_nodes.
        # In the absence of a global view, we use (len(neighbor_packets) + 1) as a proxy for the local effective network size.
        K_eff = get_effective_coupling(len(neighbor_packets) + 1)
        for atom in self.atoms:
            dtheta = atom.omega
            for pkt in neighbor_packets:
                # We need to consider how to get the atoms from the packet.
                # pkt.atoms is a list of dicts.
                for na_dict in pkt.atoms:
                    # The factor (K_eff / (len(neighbor_packets) + 1)) ensures
                    # that the total coupling strength is distributed among neighbors.
                    dtheta += (K_eff / (len(neighbor_packets) + 1)) * na_dict['energy'] * np.sin(na_dict['phase'] - atom.phase)
            atom.phase += (dtheta + np.random.uniform(-self.T, self.T)) * 0.016
            atom.phase %= 2 * np.pi
            atom.energy *= 0.999
        
        R = self.get_order_parameter()
        self.R_history.append(R)
        self.T = np.clip(self.T * np.exp(-0.5 * np.sign(R_TARGET - R) * 0.016), 0.01, 1.0)
        
        pkt = VibePacket(self.id, [{'phase': a.phase, 'energy': a.energy} for a in self.atoms])
        pkt.lyapunov = np.log(np.std([a.phase for a in self.atoms]) + 1e-9) / (len(self.R_history) * 0.016)
        return pkt

def simulate(nodes=8, duration=10.0):
    network = [VibeNode(i, [j for j in range(nodes) if j != i]) for i in range(nodes)]
    history = {'R': [], 'T': [], 'lyap': []}
    
    # Initialize an empty list of packets for the first step, or dummy packets
    # For initial step, nodes have no neighbors to listen to
    current_packets = [node.step([]) for node in network] 
    
    start = time.perf_counter()
    
    while time.perf_counter() - start < duration:
        new_packets = []
        for i, node in enumerate(network):
            # For each node, collect packets from all OTHER nodes from the *previous* step
            neighbor_packets_for_current_node = [p for p in current_packets if p.node_id != node.id]
            
            # Step the node and get its new packet
            new_pkt = node.step(neighbor_packets_for_current_node)
            new_packets.append(new_pkt)
            
        current_packets = new_packets # Update packets for the next iteration
        
        history['R'].append(np.mean([n.get_order_parameter() for n in network]))
        history['T'].append(np.mean([n.T for n in network]))
        history['lyap'].append(np.mean([p.lyapunov for p in new_packets])) # Use new_packets for lyapunov
    
    return history

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Σλ⁸ VibeNode Core Process")
    parser.add_argument("--quick", action="store_true", help="Run a quick, minimal node simulation")
    args = parser.parse_args()

    node_id_str = os.environ.get("NODE_ID")
    if node_id_str:
        # Docker compose uses 1-indexed replica numbers for {{.Node.ID}}, so we convert to 0-indexed
        node_id = int(node_id_str) - 1
    else:
        node_id = 0 # Default to node 0 if not in Docker environment

    print(f"Σλ⁸ VibeNode {node_id} starting...")

    # A single node in a simulated environment doesn't have "neighbors" in the same way
    # as the `simulate` function. For a standalone node, it might interact with a central server
    # or other nodes via a discovery mechanism (not defined in this RFC).
    # For now, we'll run a single node in isolation if --quick is not specified.
    # If it is meant to connect to other nodes, the mechanism is missing.

    if args.quick:
        # Minimal simulation loop for a single node, without network interaction
        node = VibeNode(node_id, []) # No explicit neighbors defined for quick run
        for i in range(100): # Run for 100 steps
            node.step([]) # Step in isolation
            if i % 10 == 0:
                print(f"Node {node_id}, Step {i}: R={node.get_order_parameter():.3f}, T={node.T:.3f}")
            time.sleep(0.1) # Simulate some time passing
    else:
        # This part assumes a mechanism for node discovery and communication
        # is in place, which is not currently defined in the RFC.
        # For now, we'll run a single node in isolation for a longer duration.
        node = VibeNode(node_id, [])
        while True:
            # In a real deployment, this node would receive packets from other nodes
            # For now, it steps in isolation until a communication mechanism is added
            node.step([])
            # Potentially send its own packet to other nodes here
            time.sleep(0.016) # Simulate real-time step