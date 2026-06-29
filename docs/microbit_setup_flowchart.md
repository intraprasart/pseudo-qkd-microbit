# micro:bit setup & block-code flowchart

How to build each board in **MakeCode Blocks** so it connects to the server and
runs the Pseudo-QKD protocol. The `.js` files in `firmware/` are written to
convert cleanly to Blocks — paste one in the JavaScript view, then flip to
**Blocks** to get the program below.

## 0. One-time setup (do this for BOTH boards)

1. New project at <https://makecode.microbit.org>.
2. **Extensions → Bluetooth** (this removes the Radio blocks — expected).
3. **gear → Project Settings → "No Pairing Required: Anyone can connect via
   Bluetooth."** (without this, the Python server / `bleak` cannot connect).
4. Flash Alice's project to one board, Bob's to the other.

The server identifies which board is which from the `HELLO ALICE` / `HELLO BOB`
line each one sends on connect — so it does not matter which physical board is which.

## Alice — block flowchart

```mermaid
flowchart TD
  subgraph S[Setup]
    A0([on start]) --> A1[bluetooth: start UART service] --> A2[show string A]
    C0([on bluetooth connected]) --> C1[show icon Yes] --> C2[/uart write line HELLO ALICE/]
    D0([on bluetooth disconnected]) --> D1[show icon No]
  end
  R0([on uart data received: newline]) --> R1[msg = uart read until newline]
  R1 --> R2[parts = split msg at space] --> R3{cmd = parts at 0}
  R3 -->|PREP| P1["aBit = pick random 0 to 1<br/>aBasis = R or X"] --> P2[show basis, then bit] --> P3[/uart write line: BIT round bit basis/]
  R3 -->|PEER| Q1[keep = parts at 2 equals aBasis] --> Q2[show KEEP or DROP] --> Q3[/uart write line: SIFT round decision bit/]
```

## Bob — block flowchart

```mermaid
flowchart TD
  subgraph S[Setup]
    A0([on start]) --> A1[bluetooth: start UART service] --> A2[show string B]
    C0([on bluetooth connected]) --> C1[show icon Yes] --> C2[/uart write line HELLO BOB/]
    D0([on bluetooth disconnected]) --> D1[show icon No]
  end
  R0([on uart data received: newline]) --> R1[msg = uart read until newline]
  R1 --> R2[parts = split msg at space] --> R3{cmd = parts at 0}
  R3 -->|MEAS| M1[bBasis = R or X] --> M2[show basis] --> M3[/uart write line: BASIS round basis/]
  R3 -->|RECV| V1[bBit = parts at 2 as number] --> V2[show number bBit]
  R3 -->|PEER| Q1[keep = parts at 2 equals bBasis] --> Q2[show KEEP or DROP] --> Q3[/uart write line: SIFT round decision bit/]
```

## Block recipe (which MakeCode block for each step)

| Flowchart step | MakeCode block (toolbox category) |
|----------------|-----------------------------------|
| on start | `on start` (Basic) |
| start UART service | `bluetooth start uart service` (Bluetooth) |
| show string A / B | `show string ""` (Basic) |
| on bluetooth connected / disconnected | `on bluetooth connected` / `disconnected` (Bluetooth) |
| show Yes / No icon | `show icon` (Basic) |
| send a line | `bluetooth uart write line ""` (Bluetooth) |
| on data received | `bluetooth on data received (newline)` (Bluetooth) |
| read the line | `bluetooth uart read until (newline)` (Bluetooth) |
| split into words | `split "" at ""` → returns array (Text, under Advanced) |
| cmd = first word | `... get value at 0` (Arrays) into a `cmd` variable (Variables) |
| if cmd = "PREP" … else if … | `if / else if / else` (Logic) + `"" = ""` compare (Logic) |
| random bit / basis | `pick random 0 to 1` (Math) inside an `if/else` to set "R"/"X" |
| compare bases (keep) | `"" = ""` comparing `parts get value at 2` with the stored basis (Logic) |
| store measured bit | `parts get value at 2` → `parse to number` (Text) |
| show basis / decision | `show leds` patterns (Basic) — see firmware for the LED art |
| build the reply string | `join` / `"" + ""` (Text) |

## Notes for a clean Blocks conversion

- Use `if / else` to choose `"R"` vs `"X"` and `"KEEP"` vs `"DROP"` — **not** the
  JavaScript `? :` ternary (it stays grey JS-only and won't become a block). The
  `firmware/*.js` files already follow this.
- `split`, `get value at`, and `parse to number` all exist as blocks, so the whole
  message parser builds without typing code.
