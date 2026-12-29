# Dinosaur skin (every dinosaur, in every zone)

Alex's rule: a dinosaur wears dinosaur skin. It is scaly, leathery and wrinkled, and sharp up close. This goes
for every dinosaur, also the ones that may have had feathers or down.

## What it looks like

- Fine, irregular scales all over, smaller on face, throat, hands and feet.
- Wrinkles across neck, limbs and tail, close together where the skin bends, and folds round shoulder and thigh.
- Natural, earthy colours with a pattern the animal could have had: darker back, paler belly, bands or clouds, rubbed
  lighter on top of the folds and darker in the creases. Never one flat colour.
- Beak, horn, claws, plates and spikes are smooth horn, without scales.
- No fur, down or feathers. The one exception is the microraptor, which Alex asked for with feathers.
- No bumps, spots, holes or pits in clusters. They upset people with trypophobia, Alex among them. Scales lie flat and
  close together; they never stand up as beads.
- A sturdy build. When in doubt, neck, thighs, shins and feet are thick rather than thin.

## How to get it

Derive the species from `Dino` in `dino_common.py`. `hide()` lays the skin (`dino_skin.py`) over whatever `pattern()`
paints, so a species only paints its colours. It never makes a skin of its own.

| Setting | Default | What to do with it |
|---|---|---|
| `TEX_RES` | 2048 | Leave it. 1024 looked low resolution. |
| `SCALE` | 0.05 | Size of a scale in studs, about 1/100 of the hip height. |
| `WRINKLES` | 1.0 | 0 to 1.3 |
| `RINGS` | 22 | Wrinkles per hip height of neck or limb |
| `EMBOSS` | 0.5 | Strength of the painted relief. More looks like cracked mud. On pale hides use about 0.28 (Protoceratops), or the scales look like beads. |
| `smooth_skin()` | 1 everywhere | Return near 0 on beak and horn. |

The build prints `texture: … texels a stud, … a scale`. A scale needs at least 5 texels, or it blurs. If it has fewer,
make `SCALE` larger.

Used so far: Compsognathus 0.0125, Protoceratops 0.021, Gallimimus 0.038, Kentrosaurus 0.045, Plateosaurus 0.05.

Before showing a dinosaur, look at close-ups of its head, neck and flank at the full 2048, not only at the whole animal.
