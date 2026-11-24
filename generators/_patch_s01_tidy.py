"""One-shot: three leftovers on sheet 01.

1. `PMUPLL_AVSS` is a GROUND ball but `nets.is_ground()` only matched names
   STARTING with VSS/AVSS/TVSS, so the PLL's analog ground was labelled as a
   signal. A ground pin carrying a signal net is the worst kind of silent
   defect: the PLL runs on no return path and the netlist looks fine.
2. `BT_UART_*` and `UART0_*` are cross-sheet by design (BT module on sheet 06,
   debug pads on sheet 12), so they belong in `find_orphans.py`'s XSIG set.
3. `PWM3_M0` gets the board's status LED -- a real part of the product and the
   natural use of the one PWM ball that carries nothing else.
"""
import io

P = "generators/nets.py"
s = io.open(P, encoding="utf-8").read()
OLD = '''def is_ground(pin_name: str) -> bool:
    return pin_name.startswith(("VSS", "AVSS", "TVSS"))'''
NEW = '''def is_ground(pin_name: str) -> bool:
    """True for any ground ball.

    Ground names are not only `VSS*`: the analog blocks expose `PMUPLL_AVSS`,
    `SYSPLL_AVSS`, `MIPI_CSI_RX0_AVSS` and `USB_AVSS_*`, where the ground token
    is NOT first. A startswith test therefore classifies a PLL's return ball as
    a signal and the schematic labels it with a phantom net -- the block then
    has no ground in the netlist while the drawing shows nothing wrong.
    """
    if pin_name.startswith(("VSS", "TVSS")):
        return True
    if "_AVSS" in pin_name or pin_name == "AVSS":
        return True
    return pin_name.startswith("AVSS")'''
assert s.count(OLD) == 1, "is_ground changed"
io.open(P, "w", encoding="utf-8").write(s.replace(OLD, NEW))
print("patched: is_ground matches *_AVSS")

Q = "generators/find_orphans.py"
t = io.open(Q, encoding="utf-8").read()
OLDX = '''    "SOC_USB_DP", "SOC_USB_DN",
}'''
NEWX = '''    "SOC_USB_DP", "SOC_USB_DN",
    # Bluetooth HCI: the RK3562 UART1 balls on sheet 01, the AP6256 UART pins on
    # sheet 06. AP6256 speaks H4 at 4 Mbit/s max, so these are level-1 net names
    # rather than a bus.
    "BT_UART_TX", "BT_UART_RX", "BT_UART_CTS", "BT_UART_RTS",
    # Debug console: UART0 leaves sheet 01 to the test pads / header on sheet 12.
    "UART0_TX_M0", "UART0_RX_M0",
}'''
assert t.count(OLDX) == 1, "XSIG block changed"
io.open(Q, "w", encoding="utf-8").write(t.replace(OLDX, NEWX))
print("patched: BT UART + debug UART registered cross-sheet")
