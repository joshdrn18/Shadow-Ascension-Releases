"""Bake a continuous 68 m ground atlas from CC0 source maps."""
from pathlib import Path
import numpy as np
from PIL import Image
R=Path('source')
SIZE=2048
SPAN=68.
def smooth(a,b,v):
    t=np.clip((v-a)/(b-a),0,1)
    return t*t*(3-2*t)
def tile(name):
    return np.asarray(Image.open(R/name).convert('RGB').resize((512,512),Image.Resampling.LANCZOS),dtype=np.float32)/255.
maps=[tile(x) for x in ['ground.jpg','mossground.jpg','leafground.jpg','normal.jpg','mossnormal.jpg','leafnormal.jpg']]
out=np.empty((SIZE,SIZE,3),np.uint8)
norm=np.empty_like(out)
x=np.linspace(-SPAN/2,SPAN/2,SIZE,dtype=np.float32)[None,:]
for i in range(0,SIZE,128):
    y=np.linspace(SPAN/2,-SPAN/2,SIZE,dtype=np.float32)[i:i+128,None]
    cx=4*np.sin(y*.11)+1.8*np.sin(y*.21)
    edge=1.1+.14*np.sin(y*3.1)+.19*np.sin(y*.72)+.08*np.sin(y*8.1)
    trail=1-smooth(edge-.25,edge+.65,abs(x-cx))
    moss=smooth(-.40,.48,np.sin(x*.42+y*.19)+.42*np.sin(y*.92-x*.46)+.23*np.sin(x*1.8+y*1.1))
    w=[trail,(1-trail)*moss,(1-trail)*(1-moss)]
    colors=np.zeros((len(y),SIZE,3),np.float32); normals=np.zeros_like(colors)
    for k in range(3):
        angle=[0,.73,-.48][k];scale=[2.8,3.5,2.4][k]
        u=np.floor(((x*np.cos(angle)+y*np.sin(angle))/scale%1)*512).astype(int)
        v=np.floor(((-x*np.sin(angle)+y*np.cos(angle))/scale%1)*512).astype(int)
        col=maps[k][v,u];tint=np.array([[.82,.77,.69],[.65,.76,.53],[.71,.65,.57]][k],dtype=np.float32)
        colors+=w[k][...,None]*np.power(col,2.2)*tint
        nn=maps[k+3][v,u]*2-1
        nx=nn[...,0]*np.cos(angle)-nn[...,1]*np.sin(angle);ny=nn[...,0]*np.sin(angle)+nn[...,1]*np.cos(angle)
        normals+=w[k][...,None]*np.stack([nx,ny,nn[...,2]],axis=-1)
    normals/=np.maximum(np.linalg.norm(normals,axis=-1,keepdims=True),1e-6)
    out[i:i+len(y)]=np.clip(colors,0,1)**(1/2.2)*255
    norm[i:i+len(y)]=np.clip(normals*.5+.5,0,1)*255
Image.fromarray(out).save(R/'ground-atlas.jpg',quality=93,subsampling=0)
Image.fromarray(norm).save(R/'normal-atlas.jpg',quality=96,subsampling=0)
print('Baked continuous 2048x2048 ground atlas')

# Original CC0 grass diffuse + alpha maps, merged without losing transparency.
color=Image.open(R/'grass-diffuse.jpg').convert('RGB').resize((1024,1024),Image.Resampling.LANCZOS)
alpha=Image.open(R/'grass-alpha.png').convert('L').resize(color.size,Image.Resampling.LANCZOS)
color.putalpha(alpha); color.save(R/'grass_rgba.png')
print('Prepared 1024 RGBA grass atlas')
