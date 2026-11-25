"""One-shot: SDIO_* names now cross sheet 05 -> sheet 06 (Wi-Fi), so they are
legitimate single-node nets here, exactly like BT_UART_* already was."""
import io

P = "generators/find_orphans.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''    # Debug console: UART0 leaves sheet 01 to the test pads / header on sheet 12.
    "UART0_TX_M0", "UART0_RX_M0",
}'''
NEW = '''    # Debug console: UART0 leaves sheet 01 to the test pads / header on sheet 12.
    "UART0_TX_M0", "UART0_RX_M0",
    # WLAN SDIO: the RK3562 SDMMC1 balls on sheet 05 (the MEM unit has to be
    # drawn somewhere) and the AP6256 SDIO pins on sheet 06.
    "SDIO_CLK", "SDIO_CMD", "SDIO_DETN", "SDIO_PWREN",
    "SDIO_D0", "SDIO_D1", "SDIO_D2", "SDIO_D3",
}'''
assert s.count(OLD) == 1
io.open(P, "w", encoding="utf-8").write(s.replace(OLD, NEW))
print("patched: SDIO_* registered as cross-sheet")
