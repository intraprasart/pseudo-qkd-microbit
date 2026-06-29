"""Pseudo-QKD protocol engine.

Drives the per-bit state machine: ask Alice to prepare a bit+basis, ask Bob for
a measurement basis, push the bit through the :class:`Channel`, tell Bob what he
measured, then (after all rounds) sift the key, compute QBER and derive the PQC
hybrid key. Every step is published on the :class:`EventBus` for the dashboard.
"""
from __future__ import annotations

import asyncio
import uuid

from . import config, pqc_engine
from .ble_manager import ALICE, BOB, BLEManager
from .channel import make_channel
from .events import EventBus
from .models import RoundRecord, SessionSummary


class ProtocolEngine:
    def __init__(self, bus: EventBus, ble: BLEManager) -> None:
        self.bus = bus
        self.ble = ble
        self._task: asyncio.Task | None = None
        self._step_gate = asyncio.Event()
        self._abort = False
        self.running = False

    # -- public control ----------------------------------------------------
    def is_running(self) -> bool:
        return self.running

    async def start_session(self, params: config.SessionParams) -> None:
        if self.running:
            raise RuntimeError("A session is already running.")
        if not self.ble.both_ready():
            raise RuntimeError("Both micro:bits must be connected first.")
        params = params.sanitised()
        self._abort = False
        self.running = True
        self._task = asyncio.create_task(self._run(params))

    def step(self) -> None:
        """Advance one round in step mode."""
        self._step_gate.set()

    async def stop_session(self) -> None:
        self._abort = True
        self._step_gate.set()
        if self._task:
            await self._task

    # -- the run loop ------------------------------------------------------
    async def _run(self, params: config.SessionParams) -> None:
        session_id = uuid.uuid4().hex[:12]
        channel = make_channel(params)
        records: list[RoundRecord] = []

        await self.bus.publish(
            "session_state",
            {
                "status": "running",
                "session_id": session_id,
                "params": params.__dict__,
                "progress": {"done": 0, "total": params.rounds},
            },
        )

        try:
            for r in range(1, params.rounds + 1):
                if self._abort:
                    break
                record = await self._one_round(r, channel)
                if record is None:  # hardware timeout
                    await self.bus.publish(
                        "session_state",
                        {"status": "error", "session_id": session_id,
                         "message": f"No response from micro:bit on round {r}."},
                    )
                    return
                records.append(record)
                await self.bus.publish("round", record.to_dict())
                await self.bus.publish(
                    "session_state",
                    {"status": "running", "session_id": session_id,
                     "progress": {"done": r, "total": params.rounds}},
                )

                if params.mode == "step":
                    # Wait for the operator's "Next" only when more rounds remain;
                    # after the final round we go straight to the summary.
                    if r < params.rounds:
                        self._step_gate.clear()
                        await self._step_gate.wait()
                else:
                    await asyncio.sleep(params.auto_delay_s)

            summary = self._summarise(session_id, records, params)
            await self.bus.publish("summary", summary.to_dict())
            await self.bus.publish(
                "session_state",
                {"status": "aborted" if self._abort else "complete",
                 "session_id": session_id,
                 "progress": {"done": len(records), "total": params.rounds}},
            )
        finally:
            self.running = False

    async def _one_round(self, r: int, channel) -> RoundRecord | None:
        T = config.RESPONSE_TIMEOUT_S

        # 1. Alice prepares a random bit + basis (on the device).
        await self.ble.send(ALICE, f"PREP {r}")
        line = await self.ble.await_response(ALICE, "BIT", T)
        if line is None:
            return None
        _, _rnd, bit_s, a_basis = line.split()        # "BIT <round> <bit> <basis>"
        alice_bit = int(bit_s)
        alice_basis = a_basis.upper()

        # 2. Bob picks a random measurement basis (on the device).
        await self.ble.send(BOB, f"MEAS {r}")
        line = await self.ble.await_response(BOB, "BASIS", T)
        if line is None:
            return None
        _, _rnd, b_basis = line.split()
        bob_basis = b_basis.upper()

        # 3. The qubit crosses the channel; the channel (server, in v1) computes
        #    what Bob measures, then we hand that bit to Bob's board.
        result = await channel.transmit(alice_bit, alice_basis, bob_basis)
        await self.ble.send(BOB, f"RECV {r} {result.bob_bit}")

        # 4. Public basis exchange - the server's core job: relay each board's
        #    basis to the other so they can sift independently.
        await self.ble.send(ALICE, f"PEER {r} {bob_basis}")
        await self.ble.send(BOB, f"PEER {r} {alice_basis}")

        # 5. Each board compares bases ITSELF and reports keep/drop + its bit.
        la = await self.ble.await_response(ALICE, "SIFT", T)
        lb = await self.ble.await_response(BOB, "SIFT", T)
        if la is None or lb is None:
            return None
        _, _rnd, a_dec, a_bit_s = la.split()          # "SIFT <round> <KEEP|DROP> <bit>"
        _, _rnd, b_dec, b_bit_s = lb.split()
        alice_keep = a_dec.upper() == "KEEP"
        bob_keep = b_dec.upper() == "KEEP"
        # Use the bits the devices actually report back.
        alice_bit = int(a_bit_s)
        bob_bit = int(b_bit_s)

        basis_match = alice_basis == bob_basis
        decisions_agree = alice_keep == bob_keep
        kept = alice_keep and bob_keep
        error = kept and (bob_bit != alice_bit)

        return RoundRecord(
            round=r,
            alice_bit=alice_bit,
            alice_basis=alice_basis,
            bob_basis=bob_basis,
            bob_bit=bob_bit,
            basis_match=basis_match,
            kept=kept,
            error=error,
            alice_keep=alice_keep,
            bob_keep=bob_keep,
            decisions_agree=decisions_agree,
            eve_intercepted=result.eve_intercepted,
            eve_basis=result.eve_basis,
            noise_flip=result.noise_flip,
        )

    def _summarise(self, session_id: str, records: list[RoundRecord],
                   params: config.SessionParams) -> SessionSummary:
        kept = [rec for rec in records if rec.kept]
        errors = sum(1 for rec in kept if rec.error)
        qber = (errors / len(kept)) if kept else 0.0
        sifted_bits = [rec.alice_bit for rec in kept]

        eve_detected = qber > params.qber_alarm
        hybrid = pqc_engine.derive_hybrid_key(sifted_bits, session_id, qber)

        return SessionSummary(
            session_id=session_id,
            raw_pulses=len(records),
            kept_bits=len(kept),
            discarded_bits=len(records) - len(kept),
            key_length=len(sifted_bits),
            qber=round(qber, 4),
            eve_enabled=params.eve_enabled,
            eve_detected=eve_detected,
            sifted_key_bits=sifted_bits,
            hybrid_key=hybrid,
        )
