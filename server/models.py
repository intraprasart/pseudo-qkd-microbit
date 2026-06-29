"""Data structures passed between the protocol engine, the BLE layer and the UI."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass
class RoundRecord:
    """One transmitted bit and everything that happened to it."""

    round: int
    alice_bit: int
    alice_basis: str
    bob_basis: str
    bob_bit: int
    basis_match: bool
    kept: bool
    error: bool                 # kept bit whose value disagrees with Alice's
    # On-device sifting: each board compares bases itself and decides.
    alice_keep: bool = False
    bob_keep: bool = False
    decisions_agree: bool = True  # Alice's and Bob's keep/drop verdicts match
    # Channel / Eve telemetry (educational transparency, "teacher view").
    eve_intercepted: bool = False
    eve_basis: Optional[str] = None
    noise_flip: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class HybridKey:
    """Output of the PQC hybrid key engine."""

    pseudo_qkd_key_hex: str
    pqc_secret_hex: str
    final_key_hex: str
    demo_plaintext: str
    demo_ciphertext_hex: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class SessionSummary:
    session_id: str
    raw_pulses: int
    kept_bits: int
    discarded_bits: int
    key_length: int
    qber: float
    eve_enabled: bool
    eve_detected: bool
    sifted_key_bits: list[int] = field(default_factory=list)
    hybrid_key: Optional[HybridKey] = None

    def to_dict(self) -> dict:
        d = asdict(self)
        return d
