"""One-shot: the eight HALOW nets leave sheet 01 for sheet 07."""
import io

P = "generators/find_orphans.py"
s = io.open(P, encoding="utf-8").read()

OLD = '"UART0_TX_M0", "UART0_RX_M0"'
assert s.count(OLD) == 1, s.count(OLD)
NEW = ('"UART0_TX_M0", "UART0_RX_M0",\n'
       '    "HALOW_SCK", "HALOW_MOSI", "HALOW_MISO", "HALOW_CSN",\n'
       '    "HALOW_IRQ", "HALOW_BUSY", "HALOW_RESET_N", "HALOW_WAKE"')
s = s.replace(OLD, NEW)
io.open(P, "w", encoding="utf-8").write(s)
print("patched XSIG += 8 HALOW nets")