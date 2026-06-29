// ============================================================
//  ALICE  -  Pseudo-QKD micro:bit firmware (SERIAL / USB edition)
// ------------------------------------------------------------
//  For the Windows 7 server (and any computer): the board talks over the
//  USB serial cable instead of Bluetooth. NO Bluetooth extension and NO
//  pairing settings are needed — just paste this and download.
//
//  Paste into the JavaScript view at https://makecode.microbit.org, then
//  download to the board over USB.
//
//    server -> "WHO"                     ALICE -> "HELLO ALICE"
//    server -> "PREP <round>"            ALICE -> "BIT <round> <bit> <R|X>"
//    server -> "PEER <round> <bobBasis>" ALICE -> "SIFT <round> <KEEP|DROP> <bit>"
// ============================================================

let aBit = 0
let aBasis = ""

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
        serial.writeLine("HELLO ALICE")
    } else if (parts[0] == "PREP") {
        let round = parts[1]
        aBit = Math.randomRange(0, 1)
        if (Math.randomRange(0, 1) == 0) {
            aBasis = "R"
        } else {
            aBasis = "X"
        }
        showBasis(aBasis)
        basic.pause(2000)
        basic.showNumber(aBit)
        basic.pause(1200)
        serial.writeLine("BIT " + round + " " + aBit + " " + aBasis)
    } else if (parts[0] == "PEER") {
        let round = parts[1]
        let bobBasis = parts[2]
        let keep = bobBasis == aBasis
        showDecision(keep)
        basic.pause(1200)
        let decision = "DROP"
        if (keep) {
            decision = "KEEP"
        }
        serial.writeLine("SIFT " + round + " " + decision + " " + aBit)
    }
})

basic.showString("A")
