import re, io, sys
p = r'D:\codeporjects\small-board\research\rk3562\raw\Forlinx_OK3562J-C_HW_manual.html'
h = open(p, encoding='utf-8', errors='ignore').read()
t = re.sub(r'<script.*?</script>', '', h, flags=re.S)
t = re.sub(r'<style.*?</style>', '', t, flags=re.S)
t = re.sub(r'<[^>]+>', '\n', t)
lines = [l.strip() for l in t.split('\n')]
lines = [l for l in lines if l]
out = r'D:\codeporjects\small-board\research\rk3562\raw\Forlinx_OK3562J-C_HW_manual.txt'
open(out, 'w', encoding='utf-8').write('\n'.join(lines))
print('lines', len(lines))
for i, l in enumerate(lines):
    if re.search(r'(?i)(minimum system|RESETn|PWRON|SARADC0_BOOT|RECOVERY|32\.768|STANDBY|BOOT0|POR_B)', l):
        print(i, l[:170])