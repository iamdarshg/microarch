"""One-shot: route the AP6256 control GPIOs out of sheet 01's SYS_NC list.

WHY. Sheet 06 needs five SoC GPIOs (WL_REG_ON, WL_HOST_WAKE, BT_REG_ON,
BT_WAKE, BT_HOST_WAKE) and sheet 01 currently no-connects every spare GPIO0
ball. Leaving them no-connected would make the module unreachable from software
while the schematic still looked finished.

WHICH BALLS, AND WHY NOT THE DTS ONES. Rockchip's own `rk3562-toybrick.dtsi`
puts BT on `gpio0 RK_PC5/PC6/PC7` and WLAN on `gpio0 RK_PB3/PB4`:

    BT,reset_gpio    = <&gpio0 RK_PC5 ...>   -> GPIO0_C5 = AE18
    BT,wake_gpio     = <&gpio0 RK_PC7 ...>   -> GPIO0_C7 = AE20
    BT,wake_host_irq = <&gpio0 RK_PC6 ...>   -> GPIO0_C6 = AF19
    WIFI,poweren_gpio  = <&gpio0 RK_PB3 ...> -> GPIO0_B3 = AE17
    WIFI,host_wake_irq = <&gpio0 RK_PB4 ...> -> GPIO0_B4 = AF18

That works on their board because their debug console is not on UART0. Ours is
(stage-1 bring-up must have a serial console before USB exists), and on RK3562
UART0_M0 *is* GPIO0_C6/C7 -- the exact two balls the toybrick uses for BT wake.
So we keep the vendor's WLAN pair (AE17/AF18, which collide with nothing) and
move the three BT signals to GPIO0_B5/B6 (AF16/AE15) and GPIO0_C2 (AG17), all of
which are free here.

Deliberately avoided: AF15 (GPIO0_B7 = CPU_AVS -- driving it corrupts CPU DVFS),
AG24 (GPIO0_A6 = PCIE20_CLKREQN_M0), AF23 (GPIO0_A2 shares a ball with
TSADC_SHUT_M1), AG21 (GPIO0_A7 is already the status LED), AF21 (CLK_32K_IN).

Each of these is drivable while the module's own VDDIO is 1.8 V: GPIO0 is the
PMUIO0 domain, which the datasheet pins at 3.3 V ONLY -- so all five are 3.3 V
outputs, and the AP6256 sees a 3.3 V high into a 1.8 V-referenced input. That is
over VDDIO+0.3 V and would damage the pin, so sheet 06 puts the enable/wake pins
on the 3.3 V side of a level-shift resistor divider; see its docstring.
"""
import io

P = "generators/sheet_01_soc.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''        "AG23": "PMIC_SCL", "AE23": "PMIC_SDA",
        "Y26": "BT_UART_TX", "Y25": "BT_UART_RX",
        "Y27": "BT_UART_CTS", "AA25": "BT_UART_RTS",
        "F26": "RECOVERY_N",
    }'''
NEW = '''        "AG23": "PMIC_SCL", "AE23": "PMIC_SDA",
        "Y26": "BT_UART_TX", "Y25": "BT_UART_RX",
        "Y27": "BT_UART_CTS", "AA25": "BT_UART_RTS",
        "F26": "RECOVERY_N",
        # Wi-Fi / BT control. GPIO0 is the PMUIO0 domain = 3.3 V only, while
        # AP6256 VDDIO is 1.8 V here, so sheet 06 divides these down rather than
        # driving the module's inputs directly.
        "AE17": "WIFI_REG_ON", "AF18": "WIFI_WAKE_HOST",
        "AF16": "BT_REG_ON", "AE15": "BT_WAKE", "AG17": "BT_HOST_WAKE",
    }'''
assert s.count(OLD) == 1, s.count(OLD)
s = s.replace(OLD, NEW)

OLD2 = '''    SYS_NC = (
        "AE17", "AF18", "AF16", "AE15", "1M1", "1L1", "E1", "D3",'''
NEW2 = '''    SYS_NC = (
        "1M1", "1L1", "E1", "D3",'''
assert s.count(OLD2) == 1, s.count(OLD2)
s = s.replace(OLD2, NEW2)

OLD3 = '''        "AF15", "AF23", "AF22", "1R13", "AE24",'''
NEW3 = '''        "AF15", "AF23", "AF22", "1R13", "AE24",'''
s = s.replace(OLD3, NEW3)

OLD4 = '''    for p in ("AG23", "AE23", "Y26", "Y25", "Y27", "AA25", "AF21", "AF25",
              "1P12", "D26", "F26"):'''
NEW4 = '''    for p in ("AG23", "AE23", "Y26", "Y25", "Y27", "AA25", "AF21", "AF25",
              "1P12", "D26", "F26", "AE17", "AF18", "AF16", "AE15", "AG17"):'''
assert s.count(OLD4) == 1, s.count(OLD4)
s = s.replace(OLD4, NEW4)

OLD5 = '''        "AG19", "AE18", "AE19", "AF19",'''
NEW5 = '''        "AG19", "AE18", "AE19", "AF19",'''
s = s.replace(OLD5, NEW5)

io.open(P, "w", encoding="utf-8").write(s)
print("patched: five AP6256 control GPIOs moved out of SYS_NC")
