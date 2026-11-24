"""One-shot: give the status LED its own ball + a real part.

`AG21` is the only ball on the whole 478-ball map whose primary function is a
bare PWM with nothing else competing for it (`PWM3_M0/GPIO0_A7_d`), so it is the
right place for a heartbeat/status LED. An LED with no resistor is the classic
"nobody looked" defect, and a PWM ball driving nothing is a wasted pin on a
board this dense.
"""
import io

P = "generators/sheet_01_soc.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''        # spare I2S0 data lines
        "K3", "J1", "L2", "1M2",
    )'''
OLD_ALT = '''        "K3", "J1", "L2", "1M2",             # spare I2S0 data lines
    )'''
assert s.count(OLD_ALT) == 1, "SYS_NC tail changed"
s = s.replace(OLD_ALT, '''        "K3", "J1", "L2", "1M2",             # spare I2S0 data lines
    )''')

# AG21 stays in the wire loop (not in SYS_NC) and gets a LED + resistor.
OLD2 = '''    # Recovery strap: the EVB pulls SARADC0_IN1 up, and grounding it with the
    # button forces the boot ROM into USB download mode.'''
NEW2 = '''    # Status LED on the one ball that is a bare PWM and nothing else
    # (AG21 = PWM3_M0/GPIO0_A7_d). 1k from 3V3 into a red LED is ~1.4 mA, which
    # is plenty for an indicator and keeps the ball's drive current trivial.
    led = sch.comp("Device:LED_Small", "D101", "RED", 300.0, 300.0, rot=90,
                   footprint="LED_SMD:LED_0603_1608Metric")
    S.pin_label("Device:LED_Small", "D101", 300.0, 300.0, 90, None, "1",
                "VCC_3V3")
    S.pin_label("Device:LED_Small", "D101", 300.0, 300.0, 90, None, "2",
                "LED_STAT_A")
    S.series_res("LED_STAT_A", "PWM3_M0", "1k", ref("R"), 300.0, 315.0)
    S.text("heartbeat on PWM3 (ball AG21); 1.4 mA", 300.0, 324.0,
           size=1.016, italic=True)

    # Recovery strap: the EVB pulls SARADC0_IN1 up, and grounding it with the
    # button forces the boot ROM into USB download mode.'''
assert s.count(OLD2) == 1, "recovery anchor changed"
s = s.replace(OLD2, NEW2)

io.open(P, "w", encoding="utf-8").write(s)
print("patched: status LED on PWM3")
