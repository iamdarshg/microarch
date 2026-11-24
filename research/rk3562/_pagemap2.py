import re

def pagemap(path):
    txt = open(path, encoding='utf-8', errors='ignore').read()
    pages = re.split(r'\n=== PAGE (\d+) ===\n', txt)
    out = []
    for i in range(1, len(pages), 2):
        out.append((int(pages[i]), pages[i+1]))
    return out

def find(path, patterns, label):
    pm = pagemap(path)
    print('###', label)
    for pat in patterns:
        hits = [num for num, body in pm if re.search(pat, body)]
        print(f'  {pat!r} -> {hits[:14]}')

ds = r'D:\codeporjects\small-board\research\rk3562\RK3562_datasheet_V2.1.txt'
trm1 = r'D:\codeporjects\small-board\research\rk3562\RK3562_TRM_V1.0_Part1.txt'
trm2 = r'D:\codeporjects\small-board\research\rk3562\RK3562_TRM_V1.0_Part2.txt'

find(ds, [
    r'SARADC0_BOOT',
    r'nPOR',
    r'DDRPHY_VDDQL',
    r'OTP_VCC_1V8',
    r'Table 3-1|Absolute Maximum',
    r'DC Characteristics',
    r'Pullup Resistor',
    r'Order Information',
    r'Pin Number List',
], 'DATASHEET')

find(trm1, [
    r'IO32K_EXIST',
    r'PMU_SGRF_SOC_CON1',
    r'VCCIO2 hardware voltage status',
    r'npor_out2chip_pulse_width',
    r'PD_CPU_0, PD_CPU_1',
], 'TRM1')

find(trm2, [
    r'MIPI CSI|CSIHOST',
], 'TRM2')
