// ============================================================
//  BOB  -  Pseudo-QKD micro:bit firmware (SERIAL / USB edition)
// ------------------------------------------------------------
//  For the Windows 7 server (and any computer): the board talks over the
//  USB serial cable instead of Bluetooth. NO Bluetooth extension and NO
//  pairing settings are needed — just paste this and download.
//
//    server -> "WHO"                      BOB -> "HELLO BOB"
//    server -> "MEAS <round>"             BOB -> "BASIS <round> <R|X>"
//    server -> "RECV <round> <bit>"       (Bob stores/displays it)
//    server -> "PEER <round> <aliceBasis>" BOB -> "SIFT <round> <KEEP|DROP> <bit>"
// ============================================================

let bBasis = ""
let bBit = 0

function showBasis(basis: string) {
    if (basis == "R") {
        basic.showLeds(`
            . . # . .
            . . # . .
            # # # # #
            . . # . .
            . . # . .
            `)
    } else {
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
    if (keep) {
        basic.showLeds(`
            . . . . #
            . . . # .
            # . # . .
            . # # . .
            . . # . .
            `)
    } else {
        basic.showLeds(`
            . . . . .
            . . . . .
            . . # . .
            . . . . .
            . . . . .
            `)
    }
}

serial.redirectToUSB()
serial.setBaudRate(BaudRate.BaudRate115200)

serial.onDataReceived(serial.delimiters(Delimiters.NewLine), function () {
    let msg = serial.readUntil(serial.delimiters(Delimiters.NewLine))
    let parts = msg.split(" ")
    if (parts[0] == "WHO") {
        basic.showIcon(IconNames.Yes)
        serial.writeLine("HELLO BOB")
    } else if (parts[0] == "MEAS") {
        let round = parts[1]
        if (Math.randomRange(0, 1) == 0) {
            bBasis = "R"
        } else {
            bBasis = "X"
        }
        showBasis(bBasis)
        basic.pause(2000)
        serial.writeLine("BASIS " + round + " " + bBasis)
    } else if (parts[0] == "RECV") {
        bBit = parseFloat(parts[2])
        basic.showNumber(bBit)
        basic.pause(1500)
    } else if (parts[0] == "PEER") {
        let round = parts[1]
        let aliceBasis = parts[2]
        let keep = aliceBasis == bBasis
        showDecision(keep)
        basic.pause(1200)
        let decision = "DROP"
        if (keep) {
            decision = "KEEP"
        }
        serial.writeLine("SIFT " + round + " " + decision + " " + bBit)
    }
})

basic.showString("B")
