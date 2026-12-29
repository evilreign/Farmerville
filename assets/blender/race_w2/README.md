# The races of World 2: how a look is made

Tiers 19 to 36 of the rooster race. Each look is one file here, `<look>.py`, and `../race_w2.py` builds them (its docstring has the commands).
World 1's 17 looks are the standard to beat: `../race_chickens.py`, `../race_courses.py`, `../race_courses2.py`, `../race_bridge_looks.py`, and their
pictures in `assets/previews/race_chicken_*.png`, `race_course_*.png`, `race_bridge_*.png`. Each tier is to be more impressive than the one before it.

## What a file has
| name | what |
|---|---|
| `PAINTS` | its own paints for `B.PAINTS`, keys start with `<look>_` in lower case (`sol(dark, light, scale)`, `"planks"`, `"stone"`, `"tiles"`, `"brick"`). `r_glow`, `r_gold`, `r_iron` ... of the older files may be used too |
| `THEME` | `rooster` (name on the card), `chicken` (file name: `RaceChicken_<chicken>`), `size`, `boost`, `hits` (bale, hurdle, mud, roller: short, funny, in capitals with a !), `sign` (at most 16 letters), `signColor`, `track` (Roblox material, two close colours), `infield` (material, colour), `glow` (the neon), `tint` |
| `FACE` | `(height, up, side)`: what the sign-up card shows of its head, in studs at size 1. Usual: `(0.84, 0.1, -0.02)`. Look at it with `race_w2.py face <Look>`: the eyes, the beak and all of what it wears on its head are in |
| `class Bird(RaceChicken)` | the rooster: `VARIANTS = [name]`, `PAL`, `DROP`, `IRIS`, `extras()`, `shade()` |
| `hurdle bale mud boost roller rail arch decora decorb` `(s)` | the nine pieces of the course, sizes in the docstring of `../race_courses.py` |
| `MATERIALS` | the bridge's paints: a, b, c, beam, trim, stone, block, rock (`race_bridge_looks.py` explains them; `rock=None` is mossy rock) |
| `LINE_ROPE`, `SWING` | the paint of the line between the piers; `("chain", paint)` or `("rope", paint)` for the swinging weight |
| `top(s)` | what stands on a bridge's corner piers: at most 1.7 wide, about 2.5 high |
| `hanging(s, x, z, i)` | the i-th of 7 things on the line, hanging down from (x, 0, z), about 1 long; you see it from its end, so make it round or turn it |
| `emblem(s, M)` | on the toll gate: about 1 in radius, in M's XZ plane, facing -Y |
| `BRIGHT = True` | only if the course is so pale that its picture burns out |

## Rules
- **No clustered holes, spots, dots, bumps, beads or gems, no honeycomb, no suckers, no rows of small dark gaps or teeth.** The owner has trypophobia. A few large, separate shapes are fine. Older looks break this in places (toadstool spots, stars, crack patterns): do not copy that. Broad bands, big facets, large plates and smooth gradients instead.
- The bird keeps the chicken's skeleton, face, beak and legs: `Chicken_*` clips play on it. Extra parts are weighted to its bones (`const_w`, `chain_w`): what is on the head to `Head`, tails to `Tail1`/`Tail2`, wing pieces to `Wing<s>_Upper`/`Wing<s>_Lower`. Nothing may cross the eyes or the beak, drag on the ground or cut into the legs when it runs.
- It reads at a glance from behind and from the side, at 20 studs: a silhouette of its own, two or three main colours, no mush of thin parts. Thin things need a radius of at least 0.02. A part floating by itself is fine if it is meant to (a halo, a ring).
- Budget of a bird: `TARGET_TRIS` up to 6500, `TRIS = (2000, 8000)`. Raise `LO`/`HI` if a part goes beyond. `SYMMETRIC = False` if it isn't. At most 1.55 wide in all, or it is in the runner's way.
- Course pieces: at most about 4,500 triangles for an arch or DecorA, 1,800 for the rest: phones draw many of them. Front is -Y, base at z = 0.
- **They must play the same as World 1's:** Hurdle 5 wide and about 2 high with nothing higher in the middle, so it plainly says jump. Bale 4.3 wide and 4 to 4.6 high: plainly go round. Mud flat, 4.8 x 6, nothing on it above 0.6. Boost 1.4 wide, 2.8 high, bright and friendly. Roller a 1.9 radius round thing that looks right rolling about Y, centre at z = 1.9. Rail 8 along X, post at x = -4, 3 to 3.5 high, and it joins the next one. Arch: legs at x = 9.2 and beyond, nothing below 9.8 between them, `sign(s, 11.0, ...)`, top at most 18. DecorA 7 to 11 high and at most 8 wide, DecorB about 3 to 5 high and at most 4 wide.
- `s.part("Glow")` is neon in the theme's colour. Use it for accents, in every piece but not much of any.
- Coplanar faces flicker: keep surfaces 0.02 apart. No faces inside out, no gaps you can see through, nothing floating by mistake.
- Legends and fantasy are ours to invent. No characters, logos or designs of other games, films or books.
