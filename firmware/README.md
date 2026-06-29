# micro:bit firmware (Alice & Bob)

Two micro:bits run two small programs and talk to the server over the
**Bluetooth UART (Nordic UART) service**. One board is Alice, the other is Bob.

> 📊 For a visual block-by-block flowchart of each board and the exact MakeCode
> block recipe, see [../docs/microbit_setup_flowchart.md](../docs/microbit_setup_flowchart.md).
> The `.js` files here convert cleanly to **Blocks** (no JS-only ternaries).

## 1. Create the projects in MakeCode

1. Open <https://makecode.microbit.org> and create a **new project** (do this twice
   — one for Alice, one for Bob).
2. Click **Extensions** and add **Bluetooth**.
   - ⚠️ Adding *Bluetooth* automatically removes the *Radio* blocks — that's
     expected; this build uses Bluetooth, not radio.
3. Switch the editor to **JavaScript** (top toggle) and paste:
   - `alice_microbit.js` into the Alice project
   - `bob_microbit.js` into the Bob project

## 2. Allow the server to connect (important)

By default a micro:bit demands Bluetooth pairing, which blocks `bleak`.
Turn that off:

1. In MakeCode click the **gear icon → Project Settings**.
2. Set **"No Pairing Required: Anyone can connect via Bluetooth."**
3. (Leave the other Bluetooth toggles at their defaults.)

## 3. Flash

Download each `.hex` and copy it to the matching micro:bit (drag-and-drop onto the
`MICROBIT` USB drive, or use **Connect Device** for one-click download).

## 4. Power & verify

- Power both boards (USB or battery). Each shows its letter: **A** / **B**.
- Start the server with `python run.py --ble`, open the dashboard, click
  **Connect micro:bits**.
- On connection each board shows a ✓ and sends `HELLO ALICE` / `HELLO BOB`, so the
  server learns which board is which automatically.

## What each board does

The micro:bits aren't just displays — they do the **sifting**. Each board
generates its own randomness, receives the *other* board's basis from the
server, **compares the bases itself**, and decides KEEP or DROP. The server only
relays bases between them.

## LED meaning during a run

| Display | Meaning |
|---------|---------|
| `+` (plus)  | rectilinear basis (R) chosen |
| `×` (cross) | diagonal basis (X) chosen |
| `0` / `1`   | the bit value (Alice: prepared, Bob: measured) |
| check mark  | this board decided **KEEP** (bases matched) |
| single dot  | this board decided **DROP** (bases differed) |
| ✓ / ✗       | Bluetooth connected / disconnected |

### Pacing (so the audience can follow)

Each board deliberately lingers on every step: the chosen **gate (basis) shows
for 2 seconds**, then the bit (Alice's sent bit / Bob's received bit), then the
keep/drop verdict. A board only replies to the server *after* it has displayed,
so the round plays out in order — Alice prepares, then Bob measures, then both
decide (~7–8 s per bit). Adjust the `basic.pause(...)` values in the firmware to
speed it up or slow it down.

## Wire protocol (newline-terminated)

```
server -> board : WHO                      (on connect; board replies HELLO)
server -> ALICE : PREP <round>
                  PEER <round> <bobBasis>
ALICE  -> server: HELLO ALICE              (sent on connect AND on WHO)
                  BIT  <round> <bit> <R|X>
                  SIFT <round> <KEEP|DROP> <bit>
server -> BOB   : MEAS <round>
                  RECV <round> <bit>
                  PEER <round> <aliceBasis>
BOB    -> server: HELLO BOB                (sent on connect AND on WHO)
                  BASIS <round> <R|X>
                  SIFT  <round> <KEEP|DROP> <bit>
```

The server sends `WHO` right after subscribing to notifications, so the board's
identity reply is never lost to a timing race even if the connect-time `HELLO`
arrives before the server is listening.
