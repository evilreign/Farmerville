import os
ANIMALS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Animals"))
from scan import *
from PIL import Image, ImageDraw
import numpy as np, sys
SP = {"Horse":"Grey","Cow":"Brown","Cow_Bull":None,"Sheep":"White","Goat":"White","Pig":"Pink","Pig_Hog":None,"Buffalo":"Tan","Donkey":"Grey","Llama":"White","Chicken":"White","Duck":"White","Turkey":"White","Ostrich":"White","Emu":"Pale","Rabbit":"Grey","Frog":"Green","Vulture":"White"}
COL = {'Head':(220,40,40),'Jaw':(240,160,0),'Neck':(40,90,220),'Neck2':(0,170,200),'Neck3':(120,0,200),'EarL':(0,160,0),'EarR':(0,160,0),'EarL2':(0,120,0),'EarR2':(0,120,0),'Chest':(150,150,150)}
def draw(sp, var, marks=None, S=380):
    f = os.path.join(ANIMALS, f"{sp}_{var}.glb" if var else f"{sp}.glb")
    g, m, hn, nk, necks = load(f)
    P = m['P']; dom = m['J'][np.arange(len(P)), m['W'].argmax(1)]
    jn = m['jn']
    # region around head/neck
    pts = [g.world[g.node(n)][:3,3] for n in necks + ['Head']]
    hr = np.linalg.norm(P[[jn[d] in ('Head','Jaw') for d in dom]] - hn, axis=1).max()
    c = (hn + nk) / 2; span = max(np.linalg.norm(hn-nk), hr) * 1.6 + hr*0.5
    def px(p): return ((-(p[2]-c[2]))/span*S/2 + S/2, (-(p[1]-c[1]))/span*S/2 + S/2)
    im = Image.new('RGB', (S, S), 'white'); d = ImageDraw.Draw(im)
    order = np.argsort(P[:,0])  # draw far side first? side view from +X: show all
    for i in order:
        col = COL.get(jn[dom[i]], (180,180,180))
        x, y = px(P[i]); d.point((x, y), fill=col)
    for n in necks + ['Head', 'Jaw']:
        x, y = px(g.world[g.node(n)][:3,3]); d.ellipse((x-3,y-3,x+3,y+3), outline='black')
    if marks:
        for (C, ax, r) in marks:
            u = np.cross(ax, [1,0,0]); u /= np.linalg.norm(u)
            a, b = px(C + u*r), px(C - u*r); d.line((a, b), fill='black', width=2)
    d.text((4,4), sp, fill='black')
    return im
if __name__ == '__main__':
    ims = [draw(sp, v) for sp, v in SP.items()]
    W = 6; H = (len(ims)+W-1)//W
    sh = Image.new('RGB', (W*380, H*380), 'white')
    for k, im in enumerate(ims): sh.paste(im, ((k%W)*380, (k//W)*380))
    sh.save('/tmp/neck_side.png')
