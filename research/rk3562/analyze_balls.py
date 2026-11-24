import json, re
from collections import Counter
pairs=json.load(open("pin_pairs.json"))
pairs=[(re.sub(r"\s+","",a), b) for a,b in pairs]
# ball numbering scheme
print("total", len(pairs), "unique", len(set(b for _,b in pairs)))
nums=Counter()
pat_num=Counter()
for _,b in pairs:
    m=re.match(r"^(\d+)?([A-Z]{1,2})(\d+)$", b)
    if m: pat_num[(m.group(1) or "", len(m.group(2)))] += 1
    else: print("odd ball", b)
print(pat_num)
# letters used
letters=sorted(set(re.match(r"^(\d+)?([A-Z]{1,2})\d+$",b).group(2) for _,b in pairs if re.match(r"^(\d+)?([A-Z]{1,2})\d+$",b)))
print("letter groups:", letters)
rows=Counter()
for _,b in pairs:
    m=re.match(r"^(\d+)?([A-Z]{1,2})(\d+)$",b)
    rows[(m.group(1), m.group(2))]+=1
for k,v in sorted(rows.items()): print(k, v)
