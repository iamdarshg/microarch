"""Restate the ERC figures: 360 warnings, 0 errors, five catalogued classes.

Also corrects the netlist and PCB rows in the deliverables table, which quoted
296 nets / 313 components / "4 GND zones" from an early build. Measured now:
307 nets, 322 components, 24 zones.
"""
import io

P = r"D:\CodeProjects\small-board\reports\final-report.md"
s = io.open(P, encoding="utf-8").read()

OLD = "| ERC | — | **0 errors**, 259 warnings (all catalogued, see §5) |"
NEW = "| ERC | — | **0 errors**, 360 warnings (all catalogued, see §5) |"
assert s.count(OLD) == 1, "erc row anchor %d" % s.count(OLD)
s = s.replace(OLD, NEW, 1)

OLD2 = "| Netlist | `%TEMP%\\proj.net` | 296 nets, 313 components, **0 single-node nets, 0 unwired pins** |"
NEW2 = "| Netlist | `work/root.net` | 307 nets, 322 components, **0 single-node nets, 0 unwired pins** |"
assert s.count(OLD2) == 1, "netlist row anchor %d" % s.count(OLD2)
s = s.replace(OLD2, NEW2, 1)

OLD3 = "| PCB | `kicad/small-board/small-board.kicad_pcb` | placed, 4 GND zones poured, **0 pads outside outline** |"
NEW3 = "| PCB | `kicad/small-board/small-board.kicad_pcb` | placed, 24 zones poured, **0 pads outside outline** |"
assert s.count(OLD3) == 1, "pcb row anchor %d" % s.count(OLD3)
s = s.replace(OLD3, NEW3, 1)

OLD4 = """4. **259 ERC warnings remain**, all in three catalogued classes: `pin_to_pin` 252
   (easyeda2kicad types most vendor pins `unspecified`, so ERC compares
   "unspecified to unspecified"), `lib_symbol_issues` 5 (kicad-cli loads a
   schematic standalone and never consults the project table — proven by
   re-running ERC from the project directory with a generated `fp-lib-table` and
   getting the identical count), `global_label_dangling` 2 (`UART0_TX_M0` /
   `UART0_RX_M0` leave sheet 01 for test pads)."""
NEW4 = """4. **360 ERC warnings remain and there are no errors.** All five classes are
   catalogued and none is a connectivity defect: `pin_to_pin` 334
   (easyeda2kicad types most vendor pins `unspecified`, so ERC compares
   "unspecified to unspecified" and reports every such junction),
   `lib_symbol_issues` 13 and `footprint_link_issues` 8 (kicad-cli loads a
   schematic standalone and never consults the project table — proven by
   re-running ERC from the project directory with a generated `fp-lib-table` and
   getting the identical count), and `global_label_dangling` 5 (`UART0_TX_M0` /
   `UART0_RX_M0` leave sheet 01 for test pads, and the IMU bus leaves sheet 15).
   The single ERC error this project carried — `U402.13 BAT` colliding with a
   redundant `PWR_FLAG` on `VBAT`, both typed `power_out` — was fixed by
   deleting the flag, since the charger pin is the net's real driver."""
assert s.count(OLD4) == 1, "erc para anchor %d" % s.count(OLD4)
s = s.replace(OLD4, NEW4, 1)

io.open(P, "w", encoding="utf-8", newline="").write(s)
print("ERC restated: 0 errors / 360 warnings; netlist and PCB rows corrected")
for bad in ("259 warnings", "296 nets", "4 GND zones", "pin_to_pin` 252"):
    print(("STALE " if bad in s else "gone  "), repr(bad))