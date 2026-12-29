"""Where the lasso rests: the base of the neck, by the shoulders (Animals.SPECIES.<S>.neck.base).

    cd assets/blender/measure
    python3 base.py      # prints one `base = { ... }` per species in F, to paste into the neck entry

The neck chain (Neck .. Head joints) is a polyline; a plane across it at `s` (0 = the Neck
joint in the shoulders, 1 = the Head joint) cuts the loop round the neck. F gives each
species' s, chosen by looking at side views: just above where the body meets the neck.
restCentre is the middle of the loop's extents from the bone's joint; the oval is scaled to enclose
the loop and the vertices near it (+6%): noose its longer half-axis, wide shorter over longer, across
when the longer runs side to side. head/headRadius: a ball round the head the rope keeps out of.
land: how many nooses up the neck the open loop can land without cutting the face. Animals with short or no necks keep the throat noose.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glb import GLB
from slice import weld, section, basis, contains, area_centroid
import numpy as np
A=os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'Animals'))
def chain(g):
    names=g.names; par={}
    for i,n in enumerate(g.j['nodes']):
        for c in n.get('children',[]): par[c]=i
    i=g.node('Head'); ch=['Head']
    while i in par:
        i=par[i]; nm=names[i]
        if not nm.startswith('Neck'): break
        ch.append(nm)
    return ch[::-1]  # Neck..Head
def load(b):
    g=GLB(f'{A}/{b}.glb'); m=g.mesh()
    ch=chain(g); J=[g.world[g.node(n)][:3,3] for n in ch]
    return g,m,ch,np.array(J)
def at(J,s):
    seg=np.linalg.norm(np.diff(J,axis=0),axis=1); L=seg.sum(); x=s*L
    cum=np.concatenate([[0],np.cumsum(seg)])
    k=int(np.clip(np.searchsorted(cum,x)-1,0,len(seg)-1))
    f=(x-cum[k])/seg[k]
    p=J[k]+(J[k+1]-J[k])*f
    d=(J[k+1]-J[k])/seg[k]
    # smooth the tangent near interior joints
    if len(seg)>1:
        w=0.15*L
        if k>0 and x-cum[k]<w:
            d0=(J[k]-J[k-1])/seg[k-1]; t=0.5+0.5*(x-cum[k])/w; d=d0*(1-t)+d*t
        if k<len(seg)-1 and cum[k+1]-x<w:
            d1=(J[k+2]-J[k+1])/seg[k+1]; t=0.5+0.5*(cum[k+1]-x)/w; d=d1*(1-t)+d*t
        d/=np.linalg.norm(d)
    return p,d,L
def profile(b, ss):
    g,m,ch,J=load(b); P,I=m['P'],m['I']; wid=weld(P)
    out=[]
    for s in ss:
        o,ax,L=at(J,s); u,v=basis(ax)
        best=None
        for lp in section(P,I,wid,o,ax):
            if contains(lp,o,u,v):
                ar,c=area_centroid(lp,o,u,v)
                if best is None or ar>best[0]: best=(ar,c,lp)
        if best is None: out.append(None); continue
        ar,c,lp=best; C=o+c[0]*u+c[1]*v
        pts=lp.reshape(-1,3); r=np.linalg.norm(pts-C,axis=1)
        out.append(dict(s=s,C=C,ax=ax,req=np.sqrt(ar/np.pi),rmax=r.max(),lp=lp,o=o))
    return g,m,ch,J,out

def filt_radius(lp, C, ax, nb=72, win=5):
    u,v=basis(ax)
    a,b=lp[:,0]-C, lp[:,1]-C
    s=np.linspace(0,1,6)[:,None,None]
    pts=(a[None]+s*(b-a)[None]).reshape(-1,3)
    th=np.arctan2(pts@v,pts@u); r=np.linalg.norm(pts,axis=1)
    k=((th+np.pi)/(2*np.pi)*nb).astype(int)%nb
    prof=np.zeros(nb)
    for i in range(nb):
        if (k==i).any(): prof[i]=r[k==i].max()
    ext=np.concatenate([prof[-win:],prof,prof[:win]])
    med=np.array([np.median(ext[i:i+2*win+1]) for i in range(nb)])
    return med.max()
SS=np.round(np.arange(0,1.001,0.025),3)
def measure(b, force=None):
    g,m,ch,J,out=profile(b,SS)
    good=[r for r in out if r]
    ref=np.median([r['req'] for r in good if 0.45<=r['s']<=0.8]) if any(0.45<=r['s']<=0.8 for r in good) else np.median([r['req'] for r in good])
    pick=None
    if force is not None:
        pick=min(good,key=lambda r:abs(r['s']-force))
    else:
        for r in good:
            if r['s']<0.12: continue
            if r['req']<=1.2*ref and filt_radius(r['lp'],r['C'],r['ax'])<=1.45*ref:
                pick=r; break
            if r['s']>0.6: break
        if pick is None:
            pick=min(good,key=lambda r:abs(r['s']-0.3))
    R=filt_radius(pick['lp'],pick['C'],pick['ax'])*1.05
    # bone: the chain segment holding s
    seg=np.linalg.norm(np.diff(J,axis=0),axis=1); cum=np.concatenate([[0],np.cumsum(seg)])/seg.sum()
    k=int(np.clip(np.searchsorted(cum,pick['s'])-1,0,len(seg)-1))
    bone=ch[k]; bp=J[k]
    return dict(b=b,ch=ch,s=pick['s'],C=pick['C'],ax=pick['ax'],R=R,req=pick['req'],ref=ref,bone=bone,bonePos=bp,J=J,m=m,out=out)

F={"Horse":("Horse_Bay",0.28),"Donkey":("Donkey_Grey",0.25),"Zebra":("Zebra_Brown",0.28),"Llama":("Llama_Black",0.32),"Giraffe":("Giraffe_Dark",0.25),"Gazelle":("Gazelle_Dama",0.4),"Emu":("Emu_Brown",0.2),"Ostrich":("Ostrich_Black",0.2),"Flamingo":("Flamingo_Pink",0.25),"Chicken":("Chicken_White",0.5),"Turkey":("Turkey_White",0.55),"Duck":("Duck_White",0.38),"Compsognathus":("Compsognathus_Chestnut",0.25),"Gallimimus":("Gallimimus_Brown",0.3),"Plateosaurus":("Plateosaurus_Olive",0.1),"Dodo":("Dodo_Grey",0.35),"IrishElk":("IrishElk_Chestnut",0.4),
    "Caihong":("Caihong_RainbowBlack",0.25),"Microraptor":("Microraptor_NightBlue",0.25),"Psittacosaurus":("Psittacosaurus_MossBrown",0.3),"GlowcapStag":("GlowcapStag_MossGreen",0.4),"Iguanodon":("Iguanodon_FernGreen",0.3),"Leaellynasaura":("Leaellynasaura_Brown",0.25),
    "Concavenator":("Concavenator_Orange",0.3),"Carnotaurus":("Carnotaurus_Red",0.3),"Spinosaurus":("Spinosaurus_Red",0.25),"TRex":("TRex_Black",0.2),
    "Tsintaosaurus":("Tsintaosaurus_Cream",0.2),"Quetzalcoatlus":("Quetzalcoatlus_Sand",0.2),"Brachiosaurus":("Brachiosaurus_Moss",0.25),
    "Velociraptor":("Velociraptor_Tan",0.3),"Pteranodon":("Pteranodon_Red",0.3)}
f=lambda a:", ".join(f"{x:.3f}" for x in a)
LAND_ABOVE, OPEN = 1.5, 1.6
ANTLERS={"IrishElk": 0.45, "GlowcapStag": 0.45}  # studs above the Head joint where they start: not part of the head's ball
SKULL={"Pteranodon": 0.9}  # studs from the Head joint its skull reaches: its crest and beak are longer than its neck, and not part of the ball either
for sp,(b,s) in F.items():
    e=measure(b,s); m=e['m']; P=m['P']
    r=min((x for x in e['out'] if x),key=lambda x:abs(x['s']-s))
    ax=r['ax']; lat=np.array([1.,0,0]); lat-=ax*(lat@ax); lat/=np.linalg.norm(lat); up=np.cross(ax,lat)
    if up[1]<0: up=-up
    L=r['lp'].reshape(-1,3)
    # points: section loop + vertices in a slab of the plane (rope thickness band)
    d=(P-r['C'])@ax
    R0=r['req']
    # vertices of the neck near the plane: within 0.25 R0 and within 2 R0 radially of the loop centre
    rad=np.linalg.norm((P-r['C'])-np.outer(d,ax),axis=1)
    near=P[(np.abs(d)<0.25*R0)&(rad<1.8*R0)]
    pts=np.vstack([L,near])
    pu,pl=(pts-r['C'])@up,(pts-r['C'])@lat
    cu,cl=(pu.max()+pu.min())/2,(pl.max()+pl.min())/2
    a0=(pu.max()-pu.min())/2; b0=(pl.max()-pl.min())/2
    C=r['C']+up*cu+lat*cl
    u,v=pu-cu,pl-cl
    k=np.sqrt((u/a0)**2+(v/b0)**2).max()  # enclose every point
    a,bb=a0*k*1.06,b0*k*1.06
    if a>=bb: noose,wide,across=a,bb/a,False
    else: noose,wide,across=bb,a/bb,True
    # head sphere: Head/Jaw/ear weighted verts
    hj=np.array([n in ('Head','Jaw') for n in m['jn']])
    hw=(m['W']*hj[m['J']]).sum(1)
    hn=e['J'][-1]
    H=P[(hw>0.6)&(P[:,1]-hn[1]<ANTLERS.get(sp,99))&(np.linalg.norm(P-hn,axis=1)<SKULL.get(sp,99))]
    hc=H.mean(0); hr=np.percentile(np.linalg.norm(H-hc,axis=1),75)
    # landing check (rest pose): open loop centre = C + ax*noose*LAND_ABOVE, radius noose*OPEN; head verts in its disc band?
    hd=(hw>0.3)
    HH=P[hd]
    land=0.0
    for above in np.arange(1.5,-0.01,-0.1):
        lc=C+ax*noose*above; dd=(HH-lc)@ax; rr=np.linalg.norm((HH-lc)-np.outer(dd,ax),axis=1)
        if int(((np.abs(dd)<0.15*noose)&(rr<noose*OPEN*1.15)).sum())==0:
            land=above; break
    hit=land
    rc=C-e['bonePos']
    print(f'{sp}|base = {{ bone = "{e["bone"]}", restCentre = Vector3.new({f(rc)}), restAxis = Vector3.new({f(ax)}), noose = {noose:.3f}, wide = {wide:.2f}{", across = true" if across else ""}, head = Vector3.new({f(hc-hn)}), headRadius = {hr:.3f}, land = {land:.1f} }}')
    print(f'   {sp}: k={k:.2f} a0={a0:.3f} b0={b0:.3f} land={hit:.1f} distHeadToLand={np.linalg.norm(hc-lc):.2f} hr={hr:.2f}',file=sys.stderr)
