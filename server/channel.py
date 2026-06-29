"""The quantum channel abstraction - the heart of the demonstration.

In QKD the *channel* is where the physics lives: Alice prepares a state in one
basis, it travels to Bob, and Bob measures it in his (possibly different) basis.
We isolate that behaviour behind :class:`Channel` so the rest of the system does
not care whether the bit crossed the link as:

* a relayed message inside the server   -> :class:`ServerRelayChannel`  (v1, now)
* a real beam of light Alice emits and   -> ``LightSensorChannel``       (future)
  Bob's external photodiode measures

Both produce the same :class:`ChannelResult`, so swapping them needs no change in
``protocol_engine``.
"""
from __future__ import annotations

import random
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

from . import config


@dataclass
class ChannelResult:
    bob_bit: int
    eve_intercepted: bool = False
    eve_basis: Optional[str] = None
    noise_flip: bool = False


class Channel(ABC):
    @abstractmethod
    async def transmit(self, alice_bit: int, alice_basis: str, bob_basis: str) -> ChannelResult:
        ...


class ServerRelayChannel(Channel):
    """Simulates the qubit's journey inside the server.

    Implements the standard BB84 measurement rule plus an optional
    intercept-resend eavesdropper (Eve) and symmetric channel noise:

    * matching bases  -> Bob recovers Alice's bit (unless noise/Eve interfere)
    * mismatched bases -> Bob's outcome is random (50/50)
    * Eve intercept-resend lifts the sifted-key error rate towards ~25%
    """

    def __init__(self, noise: float = 0.0, eve_enabled: bool = False,
                 seed: Optional[int] = None) -> None:
        self.noise = noise
        self.eve_enabled = eve_enabled
        self._rng = random.Random(seed)

    def _measure(self, bit: int, prep_basis: str, meas_basis: str) -> int:
        """Outcome of measuring a bit prepared in *prep_basis* using *meas_basis*."""
        if prep_basis == meas_basis:
            return bit
        return self._rng.randint(0, 1)  # wrong basis -> random result

    async def transmit(self, alice_bit: int, alice_basis: str, bob_basis: str) -> ChannelResult:
        bit_in_flight = alice_bit
        basis_in_flight = alice_basis
        eve_intercepted = False
        eve_basis: Optional[str] = None

        if self.eve_enabled:
            eve_intercepted = True
            eve_basis = self._rng.choice(config.BASES)
            # Eve measures, collapses the state, and resends in HER basis.
            eve_bit = self._measure(alice_bit, alice_basis, eve_basis)
            bit_in_flight = eve_bit
            basis_in_flight = eve_basis

        bob_bit = self._measure(bit_in_flight, basis_in_flight, bob_basis)

        noise_flip = False
        if self.noise > 0 and self._rng.random() < self.noise:
            bob_bit ^= 1
            noise_flip = True

        return ChannelResult(
            bob_bit=bob_bit,
            eve_intercepted=eve_intercepted,
            eve_basis=eve_basis,
            noise_flip=noise_flip,
        )


def make_channel(params: "config.SessionParams", seed: Optional[int] = None) -> Channel:
    return ServerRelayChannel(
        noise=params.noise, eve_enabled=params.eve_enabled, seed=seed
    )
