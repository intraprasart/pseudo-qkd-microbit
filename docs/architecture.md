# Architecture

## Components

| Layer | File | Responsibility |
|-------|------|----------------|
| BLE link | `server/ble_manager.py` | Connect to the two micro:bits, identify roles via `HELLO`, send/receive newline-framed lines. `RealBLEManager` (bleak) or `MockBLEManager`. |
| Channel | `server/channel.py` | The "physics": how Alice's bit reaches Bob (the measurement collapse). `ServerRelayChannel` (BB84 rule + noise + intercept-resend Eve). Swappable for a future light-sensor channel. |
| Protocol | `server/protocol_engine.py` | Per-round orchestration; relays bases between boards; QBER; pacing (auto/step). **Sifting (keep/drop) happens on the micro:bits, not here** - the server cross-checks the two boards' verdicts. |
| PQC | `server/pqc_engine.py` | Combines the sifted key with a PQC shared secret via a KDF into a hybrid session key (educational). |
| Transport | `server/events.py`, `server/app.py` | Event bus + FastAPI REST/WebSocket; serves the dashboard. |
| UI | `web/` | Live dashboard over WebSocket. |

## Data flow per round

```
PREP ─► Alice picks (bit, basis) on her board ─► BIT  back to server
MEAS ─► Bob picks measurement basis on his board ─► BASIS back to server
          server: channel.transmit(alice_bit, alice_basis, bob_basis) ─► bob_bit
RECV ─► Bob's board stores/displays bob_bit
          server relays bases (its core job):
PEER ─► Alice's board gets Bob's basis      PEER ─► Bob's board gets Alice's basis
          each board COMPARES bases itself and decides keep/drop:
SIFT ◄─ Alice: KEEP|DROP + bit              SIFT ◄─ Bob: KEEP|DROP + bit
          server: cross-check verdicts, record round, broadcast to dashboard
```

A round is *kept* only when **both** boards say KEEP (they should always agree,
since both just test `alice_basis == bob_basis`; a disagreement flags a link
fault). After all rounds: QBER = errors / kept, derive hybrid key, broadcast
summary.

## Wire protocol (BLE UART, newline-terminated)

```
server -> ALICE : PREP <round>
                  PEER <round> <bobBasis>
ALICE  -> server: HELLO ALICE
                  BIT  <round> <bit> <R|X>
                  SIFT <round> <KEEP|DROP> <bit>
server -> BOB   : MEAS <round>
                  RECV <round> <bit>
                  PEER <round> <aliceBasis>
BOB    -> server: HELLO BOB
                  BASIS <round> <R|X>
                  SIFT  <round> <KEEP|DROP> <bit>
```

`R` = rectilinear (+), `X` = diagonal (×).

## WebSocket events (server → browser)

| type | payload |
|------|---------|
| `status` | `{mode, message?, error?}` |
| `connections` | `{ALICE: bool, BOB: bool}` |
| `session_state` | `{status, session_id, progress:{done,total}, params?, message?}` |
| `round` | a `RoundRecord` |
| `summary` | a `SessionSummary` (incl. hybrid key) |
| `ble_line` | `{role, line}` raw link traffic (debug log) |

`status`, `connections`, `session_state`, `summary` are *sticky* — replayed to a
client that connects mid-session.

## REST API (browser → server)

| method | path | body | effect |
|--------|------|------|--------|
| POST | `/api/connect` | – | scan + connect to micro:bits |
| POST | `/api/session/start` | `{rounds, noise, eve_enabled, mode}` | run a session |
| POST | `/api/session/step` | – | advance one round (step mode) |
| POST | `/api/session/stop` | – | abort the session |
| GET | `/api/status` | – | current mode/connections/running |

## Future: external light-sensor channel

Implement a new `Channel` subclass (e.g. `LightSensorChannel`) whose `transmit`
does **not** compute Bob's bit — instead Alice physically emits and Bob's sensor
reports a real measurement back over BLE (the `RECV` step is replaced by a local
sensor read on Bob's board). Because the protocol engine only depends on the
`Channel` interface — and the keep/drop sifting already lives on the boards —
nothing else changes.
