"""PQC hybrid key engine (educational).

The sifted Pseudo-QKD key is combined with a post-quantum "shared secret" via a
key-derivation function to form a single hybrid session key:

    final_key = KDF( pseudo_qkd_key || pqc_shared_secret || session_id || qber )

This mirrors real-world *hybrid* key establishment (e.g. ML-KEM/Kyber combined
with another source) and the defence-in-depth idea. The PQC secret here is a
stand-in, not a real Kyber encapsulation - this module is for teaching the data
flow, not for production security.
"""
from __future__ import annotations

import hashlib
import os

from .models import HybridKey

DEMO_MESSAGE = "QUANTUM SAFE"


def _bits_to_bytes(bits: list[int]) -> bytes:
    out = bytearray()
    for i in range(0, len(bits), 8):
        chunk = bits[i:i + 8]
        byte = 0
        for b in chunk:
            byte = (byte << 1) | (b & 1)
        byte <<= (8 - len(chunk))  # left-align a trailing partial byte
        out.append(byte)
    return bytes(out)


def _keystream(key: bytes, length: int) -> bytes:
    """SHA-256 counter-mode keystream (dependency-free, educational)."""
    out = bytearray()
    counter = 0
    while len(out) < length:
        out.extend(hashlib.sha256(key + counter.to_bytes(4, "big")).digest())
        counter += 1
    return bytes(out[:length])


def derive_hybrid_key(sifted_bits: list[int], session_id: str, qber: float) -> HybridKey:
    pseudo_qkd_key = _bits_to_bytes(sifted_bits)

    # Stand-in for a post-quantum KEM shared secret (what Kyber would output).
    pqc_secret = os.urandom(32)

    material = (
        pseudo_qkd_key
        + pqc_secret
        + session_id.encode()
        + f"{qber:.4f}".encode()
    )
    final_key = hashlib.sha256(material).digest()

    # Tiny symmetric-encryption demo using the hybrid key.
    pt = DEMO_MESSAGE.encode()
    ct = bytes(a ^ b for a, b in zip(pt, _keystream(final_key, len(pt))))

    return HybridKey(
        pseudo_qkd_key_hex=pseudo_qkd_key.hex(),
        pqc_secret_hex=pqc_secret.hex(),
        final_key_hex=final_key.hex(),
        demo_plaintext=DEMO_MESSAGE,
        demo_ciphertext_hex=ct.hex(),
    )
