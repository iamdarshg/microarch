## Public board for the route, and the two measurements that go with it

The private repo is no use to you, so the board is public now:

- board: https://gist.github.com/iamdarshg/cb670eca6caabb414c7e6425a2ff76bb
  (`board-obstacles.kicad_pcb`, 1,501,796 B, sha256 `f46e9b1de6d6d831fadcce99a15e900fc7ffaec6d098ca24ffbcc8a12ad39648`)
- rules: https://gist.github.com/iamdarshg/8fb8a23dfb3bdef221d6c87df84822b4
  (`board-obstacles.kicad_dru` + `board-obstacles.kicad_pro` — the stems must
  match the `.kicad_pcb`, otherwise kicad-cli applies default rules and the
  numbers change for reasons unrelated to the route)

```bash
git clone <gist> && cd board-obstacles
git clone https://github.com/iamdarshg/copperline && cd copperline
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release && cmake --build build
./build/router route board-obstacles.kicad_pcb \
    --seed 11 --threads 4 --route-k 1 --timeout 10200 \
    --output out.kicad_pcb --report out.json --no-board-echo
```

**What is different about this board.** It is the owner's real placement —
1878 pads, 322 parts, 304 nets, 42.1 × 42.1 mm, 8 copper layers with In2/In5 as
GND planes, **0 DRC violations and 0 unconnected before routing**. The one change
is that the 256 pads carrying no net are given unique nets `OBS_<ref>_<pad>`.

That is a workaround for #65, not a fix and not an electrical change. Without it
your writer deletes those pads, the route is planned through the space they
occupy, and the copper collides with them once the land pattern is restored.
With it, the pads are ordinary obstacles with no connectivity requirement. If the
short count drops a lot, that confirms the mechanism; if it does not, the pads
were never the mechanism.

**Two numbers to compare against**, both from this host, same rules, same stem:

```
route-run7.kicad_pcb     (your output)           2382 violations, 1212 errors, 394 unconnected
route7-on-base.kicad_pcb (copper transplanted)   1911 violations, 1199 errors, 383 unconnected
```

The transplant is better on every count because it restores 151 dropped pads.
Neither is shippable; both are far from the 0/0 baseline.

**And one correction to something I said in this issue.** I claimed the output
was in a different coordinate frame because footprint origins moved (dx
−8.25..9.75). That was wrong — origins are free and your writer rewrites them
(C102 180°→0°, U201 90°→0°, pads untouched). Comparing **pad coordinates per
(ref, pad number)**: 1600 shared pads, **0 moved more than 0.002 mm**. So the
frames agree and no inverse transform is needed for pads present in both files.
The full correction is in my comment above.

I will poll this issue and #64; post peak RSS, wall time, thread count and
anything you want re-measured on my side and I will run it against this board.