#KMAT 3D渲染程序
#3D点旋转采用矩阵等效算法
#3Dto2D采用透视投影
#注:此KM3D包含服务于CubeGame的拓展内容
#KM3Dv1.0(本程序)
from math import *
from hpprime import *
C=[160,120]

fov_N=130

try:
  ticks()
except:
  def ticks():
    return eval("TICKS()") 
def wait(t):
  st=ticks()
  while ticks()-st<1000*t:
    pass
    
def clearP():
  global PL,PLS
  PL={}
  PLS=[]

def turn(xyz=[0,0,0],dtc=[1,0,1,0]):
  x,y,z=xyz
  cy,sy,cx,sx=dtc
  x2=x*cy-z*sy
  y2=y
  z2=x*sy+z*cy
  x3=x2
  y3=y2*cx-z2*sx
  z3=y2*sx+z2*cx
  return [x3,y3,z3]

def to3D(xyz,Cps=[0,0,0],dtc=[1,0,1,0]):
  for i in range(len(Cps)):
    xyz[i]-=Cps[i]
  xyz=turn(xyz,dtc)  
  return xyz

def to2D(xyz,fov=fov_N):
  fac=fov/xyz[2]
  x=C[0]+fac*xyz[0]
  y=C[1]-fac*xyz[1]
  return [x,y]

def back(ps):
  if ps[0][2]>1:
    xyz0=ps[0]
    xyz1=ps[1]
  else:
    xyz0=ps[1]
    xyz1=ps[0]
  x0,y0,z0=xyz0
  x1,y1,z1=xyz1
  t=(1-z0)/(z1-z0)
  x=x0+t*(x1-x0)
  y=y0+t*(y1-y0)
  z=1
  return [x,y,z]
  
def Kstr(ls):
  text=ls[0]+ls[2]-ls[1]
  return text

def pixon3D(xyz,c,g,Cps=[0,0,0],dtc=[1,0,1,0]):
  xyz=to3D(xyz,Cps,dtc)
  if xyz[2]>=0.1:
    x,y=to2D(xyz)
    pixon(g,x,y,c)
    

def line3D(xyz1,xyz2,c,g,Cps=[0,0,0],dtc=[1,0,1,0]):
  ps=[to3D(xyz1,Cps,dtc),to3D(xyz2,Cps,dtc)]
  if ps[1][2]<ps[0][2]:
    ps.append(ps[0])
    ps.pop(0)
  if ps[1][2]>1:
    if ps[0][2]<1:
      ps[0]=back(ps)
    x1,y1=to2D(ps[0])
    x2,y2=to2D(ps[1])
    line(g,x1,y1,x2,y2,c)

DEL=[0b101000,0b100001,0b100100,0b100010,
     0b001010,0b001001,0b000101,0b000110,
     0b011000,0b010001,0b010100,0b010010]

DEL2=[0b111100000000,0b000000001111,
      0b100011001000,0b001000110010,
      0b000110010001,0b010001100100]

def del_line(mod=0b111111,ps=[0,0,0],Dm=1):
  x,y,z=ps
  Linfo=0b111111111111
  for i in range(len(DEL)):
    if not mod&DEL[i] and Dm==1:
      Linfo&=~(1<<(11-i))
  if x%2==1:
    if not mod&0b001000:
      Linfo&=~DEL[2]
    if not mod&0b000100:
      Linfo&=~DEL[3]
  if y%2==1:
    if not mod&0b100000:
      Linfo&=~DEL[0]
    if not mod&0b010000:
      Linfo&=~DEL[1]
  if z%2==1:
    if not mod&0b000010:
      Linfo&=~DEL[4]
    if not mod&0b000001:
      Linfo&=~DEL[5]
  return Linfo

def del_y(Minfo,Mod):
  if Mod&0b01:
    Minfo&=0b111100000000
  elif Mod&0b10:
    Minfo&=0b000000001111
  return Minfo

#去重了
def cube(xyz,c,g,Cps=[0,0,0],dtc=[1,0,1,0],mod=0b111111,D=1,mod2=0b11):
  x,y,z=xyz
  mod=del_line(mod,xyz,D)
  mod=del_y(mod,mod2)
  if mod&0b100000000000: 
    line3D([x,y,z],[x,y,z+40],c,g,Cps,dtc)
  if mod&0b010000000000: 
    line3D([x,y,z+40],[x+40,y,z+40],c,g,Cps,dtc)
  if mod&0b001000000000: 
    line3D([x+40,y,z+40],[x+40,y,z],c,g,Cps,dtc)
  if mod&0b000100000000: 
    line3D([x+40,y,z],[x,y,z],c,g,Cps,dtc)

  if mod&0b000010000000:
    line3D([x,y,z],[x,y-40,z],c,g,Cps,dtc)
  if mod&0b000001000000: 
    line3D([x,y,z+40],[x,y-40,z+40],c,g,Cps,dtc)
  if mod&0b000000100000: 
    line3D([x+40,y,z+40],[x+40,y-40,z+40],c,g,Cps,dtc)
  if mod&0b000000010000: 
    line3D([x+40,y,z],[x+40,y-40,z],c,g,Cps,dtc)
  
  if mod&0b000000001000: 
    line3D([x,y-40,z],[x,y-40,z+40],c,g,Cps,dtc)
  if mod&0b000000000100: 
    line3D([x,y-40,z+40],[x+40,y-40,z+40],c,g,Cps,dtc)
  if mod&0b000000000010: 
    line3D([x+40,y-40,z+40],[x+40,y-40,z],c,g,Cps,dtc)
  if mod&0b000000000001: 
    line3D([x+40,y-40,z],[x,y-40,z],c,g,Cps,dtc)

def ps_run(xyz,dtc,L):
  cy,sy,cp,sp=[dtc[0],-dtc[1],dtc[2],-dtc[3]]
  dx=-cp*sy
  dy=-sp
  dz=cp*cy
  x=xyz[0]+dx*L
  y=xyz[1]+dy*L
  z=xyz[2]+dz*L
  return [x,y,z]

def show_floor(p1,p2,Cps=[0,0,0],dtc=[1,0,1,0]):
  x0,y0,z0=p1
  x1,y1,z1=p2
  for i in range(x1-x0+2):
    line3D([x0*40+i*40,40,z0*40],[x0*40+i*40,40,z1*40+40],0,1,Cps,dtc)
  for i in range(z1-z0+2):
    line3D([x0*40,40,z0*40+i*40],[x1*40+40,40,z0*40+i*40],0,1,Cps,dtc)

def FOV(n):
  global fov_N
  fov_N+=n
  return fov_N

#KMAT 2026