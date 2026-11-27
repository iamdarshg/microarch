import re

def pagemap(path):
    txt = open(path, encoding='utf-8', errors='ignore').read()
    pages = re.split(r'\n=== PAGE (\d+) ===\n', txt)
    return [(int(pages[i]), pages[i+1]) for i in range(1, len(pages), 2)]

def find(path, patterns, label):
    pm = pagemap(path)
    print('###', label)
    for pat in patterns:
        hits = [num for num, body in pm if re.search(pat, body)]
        print(f'  {pat!r} -> {hits[:14]}')

ds = r'D:\CodeProjects\small-board\research\rk3562\RK3562_datasheet_V2.1.txt'

find(ds, [
    r'FCCSP478L \(body',
    r'Support 32bits data width',
    r'DDR3L-2133|DDR3-2133',
    r'Support 2 MIPI CSI RX',
    r'Support 1 channel DSI',
    r'SDIO 3\.0|SDIO3\.0',
    r'Support one USB2\.0 Host',
    r'one PCIe2\.1 and one USB3\.0',
    r'10 UART|10 UARTs|UART',
    r'16 PWM|PWM0~PWM15',
    r'6 I2C|I2C Master',
    r'3 SPI|SPI controller',
    r'GPIO x108',
    r'Moisture sensitivity',
    r'Table 3-1',
    r'Table 3-2',
    r'Pullup Resistor',
    r'Table 2-1',
    r'Figure 1-1',
    r'1190',
], 'DS V2.1')
