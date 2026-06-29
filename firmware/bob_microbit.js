// ============================================================
//  BOB  -  Pseudo-QKD micro:bit firmware (MakeCode JavaScript)
// ------------------------------------------------------------
//  Paste this into the JavaScript view at https://makecode.microbit.org
//  Requires the "Bluetooth" extension (see firmware/README.md) and
//  "No Pairing Required (JustWorks)" in Project Settings.
//
//  Bob's job (all on this board):
//    1. choose a random measurement basis
//    2. receive the bit he measured (from the channel, via the server)
//    3. receive Alice's basis from the server
//    4. COMPARE the two bases himself -> decide KEEP or DROP
//    5. report his decision + bit
//
//    server -> "MEAS <round>"              BOB -> "BASIS <round> <R|X>"
//    server -> "RECV <round> <bit>"        (Bob just stores/displays it)
//    server -> "PEER <round> <aliceBasis>" BOB -> "SIFT <round> <KEEP|DROP> <bit>"
// ============================================================

let bBasis = ""
let bBit = 0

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
    bluetooth.uartWriteLine("HELLO BOB")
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
        bluetooth.uartWriteLine("HELLO BOB")
    } else if (parts[0] == "MEAS") {
        let round = parts[1]
        if (Math.randomRange(0, 1) == 0) {
            bBasis = "R"
        } else {
            bBasis = "X"
        }
        // show Bob's chosen measurement gate for 2 seconds
        showBasis(bBasis)
        basic.pause(2000)
        bluetooth.uartWriteLine("BASIS " + round + " " + bBasis)
    } else if (parts[0] == "RECV") {
        bBit = parseFloat(parts[2])
        // show the bit Bob measured, and let it linger
        basic.showNumber(bBit)
        basic.pause(1500)
    } else if (parts[0] == "PEER") {
        let round = parts[1]
        let aliceBasis = parts[2]
        let keep = aliceBasis == bBasis          // compare on-device
        showDecision(keep)
        basic.pause(1200)                        // let the keep/drop verdict show
        let decision = "DROP"
        if (keep) {
            decision = "KEEP"
        }
        bluetooth.uartWriteLine("SIFT " + round + " " + decision + " " + bBit)
    }
})

bluetooth.startUartService()
basic.showString("B")
