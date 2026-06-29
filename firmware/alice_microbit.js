// ============================================================
//  ALICE  -  Pseudo-QKD micro:bit firmware (MakeCode JavaScript)
// ------------------------------------------------------------
//  Paste this into the JavaScript view at https://makecode.microbit.org
//  Requires the "Bluetooth" extension (see firmware/README.md) and
//  "No Pairing Required (JustWorks)" in Project Settings.
//
//  Alice's job (all on this board):
//    1. generate a random bit + basis
//    2. receive Bob's basis from the server
//    3. COMPARE the two bases herself -> decide KEEP or DROP
//    4. report her decision + bit
//
//    server -> "PREP <round>"            ALICE -> "BIT <round> <bit> <R|X>"
//    server -> "PEER <round> <bobBasis>" ALICE -> "SIFT <round> <KEEP|DROP> <bit>"
// ============================================================

let aBit = 0
let aBasis = ""

function showBasis(basis: string) {
    if (basis == "R") {            // rectilinear  (+)
        basic.showLeds(`
            . . # . .
            . . # . .
            # # # # #
            . . # . .
            . . # . .
            `)
    } else {                       // diagonal  (x)
        basic.showLeds(`
            # . . . #
            . # . # .
            . . # . .
            . # . # .
            # . . . #
            `)
    }
}

function showDecision(keep: boolean) {
    if (keep) {                    // KEEP = check mark
        basic.showLeds(`
            . . . . #
            . . . # .
            # . # . .
            . # # . .
            . . # . .
            `)
    } else {                       // DROP = small dot
        basic.showLeds(`
            . . . . .
            . . . . .
            . . # . .
            . . . . .
            . . . . .
            `)
    }
}

bluetooth.onBluetoothConnected(function () {
    basic.showIcon(IconNames.Yes)
    basic.pause(300)
    bluetooth.uartWriteLine("HELLO ALICE")
})

bluetooth.onBluetoothDisconnected(function () {
    basic.showIcon(IconNames.No)
})

bluetooth.onUartDataReceived(serial.delimiters(Delimiters.NewLine), function () {
    let msg = bluetooth.uartReadUntil(serial.delimiters(Delimiters.NewLine))
    let parts = msg.split(" ")
    if (parts[0] == "WHO") {
        // server asks who we are (reliable handshake — replies only after the
        // server is already listening, so the identity is never missed)
        bluetooth.uartWriteLine("HELLO ALICE")
    } else if (parts[0] == "PREP") {
        let round = parts[1]
        aBit = Math.randomRange(0, 1)
        if (Math.randomRange(0, 1) == 0) {
            aBasis = "R"
        } else {
            aBasis = "X"
        }
        // 1) show the chosen gate (basis) for 2 seconds so the audience sees it
        showBasis(aBasis)
        basic.pause(2000)
        // 2) then show the bit Alice is sending, and let it linger
        basic.showNumber(aBit)
        basic.pause(1200)
        // 3) reply to the server AFTER the display, so Bob acts only after Alice
        bluetooth.uartWriteLine("BIT " + round + " " + aBit + " " + aBasis)
    } else if (parts[0] == "PEER") {
        let round = parts[1]
        let bobBasis = parts[2]
        let keep = bobBasis == aBasis            // compare on-device
        showDecision(keep)
        basic.pause(1200)                        // let the keep/drop verdict show
        let decision = "DROP"
        if (keep) {
            decision = "KEEP"
        }
        bluetooth.uartWriteLine("SIFT " + round + " " + decision + " " + aBit)
    }
})

bluetooth.startUartService()
basic.showString("A")
