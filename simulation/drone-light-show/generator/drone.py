#!/usr/bin/env python3
"""Placeholder quadcopter. Swap web/drone.glb and gazebo/models/show_drone/meshes/drone.glb for your real drone when you have it."""
import math, os
from meshkit import Mesh, write_glb
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D=Mesh()
D.ball('shell',(0,0,.03),(.12,.09,.05),16,8); D.box('frame',-.10,.10,-.05,.05,-.03,.03,bottom=True)
for i in range(4):
    a=math.pi/4+i*math.pi/2; x,y=.21*math.cos(a),.21*math.sin(a)
    D.beam('frame',(0,0,.01),(x,y,.01),.028,.018); D.cyl('motor',(x,y,-.01),(x,y,.05),.024,seg=10); D.cyl('disc',(x,y,.055),(x,y,.058),.125,seg=20)
    for s in(0,1): D.beam('frame',(x-.12*math.cos(a+s*1.57),y-.12*math.sin(a+s*1.57),.06),(x+.12*math.cos(a+s*1.57),y+.12*math.sin(a+s*1.57),.06),.018,.004) if s==0 else None
    D.beam('frame',(x*.45,y*.45,0),(x*.62,y*.62,-.085),.012)
M={'_tex':{},'shell':dict(color=(.82,.83,.85),rough=.35),'frame':dict(color=(.02,.02,.025),rough=.5),'motor':dict(color=(.35,.35,.38),rough=.3,metal=.8),'disc':dict(color=(.5,.55,.6),alpha=.22,rough=.4)}
os.makedirs(f'{R}/gazebo/models/show_drone/meshes',exist_ok=True)
write_glb(f'{R}/web/drone.glb',D,M,True); write_glb(f'{R}/gazebo/models/show_drone/meshes/drone.glb',D,M,False); print('drone',D.tris(),'triangles')
