#可能这像MC
#KMAT 2026
#cncalc@kaimiao|Bilibili@凯喵仔|hpcalc@kaimiao
#此程序用于测试3D渲染
#CubeGamev1.1(本程序)
'''
注意：如果在我发布的公开渠道下载本软件
详细说明参考附带的说明文档,如果不是在
那些渠道下载,我不能保证文档是否存在
'''
from KM3D import *
from urandom import *

FPSv=1
fpsT=30
Gv=8
Gjp=[0,51,0]

dt=[0,0]
dtc=[1,0,1,0]
Cps=[320,100,320]
Mtext=[":水平视野距离",":FOV",":移动速度",":相机速度",":方块连接剔除(2为OFF)",":最大帧数",":Fps显示(2为OFF)",":竖直视野距离",":超级剔除竖直距离"]
Mvar=[2,130,4,4,1,30,2,4,3]
MvarMAX=[99,200,99,99,2,144,2,99,99]
MAP=[]
world=[16,16,16]
#MAP[y][z][x]

MAPd=[1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0]
for i in range(world[1]):
  Floor=[]
  for j in range(world[2]):
    Floor.append([])
    for k in range(world[0]):
      Floor[j].append(MAPd[i])
  MAP.append(Floor)
def dtcs(dt):
    return [cos(radians(-dt[0])),sin(radians(-dt[0])),cos(radians(-dt[1])),sin(radians(-dt[1]))]

def drop():
  global Gjp
  x,y,z=Cps
  y-=61
  u=psC([x,y,z])
  if MAP[u[1]][u[2]][u[0]]==0:
    Gjp[2]=1
    if Gjp[0]==0:
      y-=FPSv*Gv
  else:
    Gjp[2]=0
  return [x,y+61,z]

def Jump():
  x,y,z=Cps
  u=psC([x,y+21,z])
  u[1]=min(u[1],world[1]-1)
  if Gjp[0]!=0:
    if Gjp[0]<Gjp[1] and y<world[1]*40-2 and MAP[u[1]][u[2]][u[0]]==0:
      Gadd=FPSv*Gv
      Gjp[0]+=Gadd
      y=min(y+Gadd,world[1]*40-2 )
    else:
       Gjp[0]=0
  return [x,y,z]

def Check(ps):
  u=psC(ps)
  TF=0
  if MAP[u[1]][u[2]][u[0]]==1 or MAP[u[1]-1][u[2]][u[0]]==1:
    TF=1
  return TF

def del_ps(x,y,z,ps):
  mod=0b00
  if  y>ps[1]+Mvar[8]:
    mod=0b10
  elif y<ps[1]-Mvar[8]:
    mod=0b01
  return mod

def move(Cad):
  speed=Mvar[2]*FPSv
  Cc=dtc[0]
  Cs=dtc[1]
  Caddd=[0,0,0]
  if keyboard()&(1<<33):
    Caddd[0]+=speed*Cs
    Caddd[2]+=speed*Cc 
  if keyboard()&(1<<38):
    Caddd[0]+=-speed*Cs
    Caddd[2]+=-speed*Cc 
  if keyboard()&(1<<39):
    Caddd[0]+=speed*Cc
    Caddd[2]+=-speed*Cs 
  if keyboard()&(1<<37): 
    Caddd[0]+=-speed*Cc
    Caddd[2]+=speed*Cs
  Cadd=[Cad[0]+Caddd[0],Cad[1],Cad[2]+Caddd[2]]
  Cadd[0]=min(Cadd[0],world[1]*40-1)
  Cadd[0]=max(Cadd[0],1)
  Cadd[2]=min(Cadd[2],world[2]*40-1)
  Cadd[2]=max(Cadd[2],1)
  if Check(Cadd)==0:
    return Cadd
  else:
    return Cad

def psC(xyz):
  ps=[int(xyz[0]/40),int(xyz[1]/40),int(xyz[2]/40)]
  return ps
  
def cube_c(xyz):
  dta=0b111111
  x,y,z=xyz
  if x!=0:
    if MAP[y][z][x-1]!=0:
      dta &=~ 0b001000
  if x!=world[0]-1:
    if MAP[y][z][x+1]!=0:
      dta &=~ 0b000100
  if y!=0:
    if MAP[y-1][z][x]!=0:
      dta &=~ 0b010000
  if y!=world[1]-1:
    if MAP[y+1][z][x]!=0:
      dta &=~ 0b100000
  if z!=0:
    if MAP[y][z-1][x]!=0:
      dta &=~ 0b000010
  if z!=world[2]-1:
    if MAP[y][z+1][x]!=0:
      dta &=~ 0b000001
  return dta

def show_cube():
  ps=psC(Cps)
  AP=[]
  for x in range(max(0,ps[0]-Mvar[0]),min(world[0],ps[0]+Mvar[0])):
    for z in range(max(0,ps[2]-Mvar[0]),min(world[2],ps[2]+Mvar[0])):
      for y in range(max(0,ps[1]-Mvar[7]),min(world[1],ps[1]+Mvar[7])):
        if MAP[y][z][x]==1 and y!=0:
          cube([x*40,y*40+40,z*40],0,1,Cps,dtc,cube_c([x,y,z]),Mvar[4],del_ps(x,y,z,ps))
        if y==0:
          AP.append([x,y,z])
  if AP!=[]:
    show_floor(AP[0],AP[-1],Cps,dtc)
 
gtt=""
def show():
  dimgrob(1,320,240,16777215)
  show_cube()
  clearP()
  line(1,155,120,165,120,255)
  line(1,160,115,160,125,255)
  if Mvar[6]==1:
    textout(1,0,0,str(int(fpsT))+"/"+str(Mvar[5]),0)
  strblit(0,0,0,320,240,1)

def show_menu(n):
  dimgrob(1,320,240,16777215)
  for i in range(len(Mtext)):
    textout(1,1,20*i,str(Mvar[i]),0)
    textout(1,40,20*i,Mtext[i],0)
  rect(1,0,20*n,38,20,0)
  textout(1,0,220,"按ESC返回",0)
  strblit(0,0,0,320,240,1)

def menu():
  global Mvar
  Cn=0
  bk=ticks()
  while not keyboard()&(1<<4):
    if keyboard()&(1<<2) and ticks()-bk>=150:
      if Cn>0:
        Cn-=1
      else:
        Cn=len(Mvar)-1
      bk=ticks()
    elif keyboard()&(1<<12) and ticks()-bk>=150:
      if Cn<len(Mvar)-1:
        Cn+=1
      else:
        Cn=0
      bk=ticks()
    if keyboard()&(1<<45) and ticks()-bk>=150:
        Mvar[Cn]=max(1,Mvar[Cn]-1)
        bk=ticks()
    elif keyboard()&(1<<50) and ticks()-bk>=150:
      Mvar[Cn]=min(Mvar[Cn]+1,MvarMAX[Cn])
      bk=ticks()
    show_menu(Cn)
  fov=FOV(0)
  FOV(fov-Mvar[1])

def cube_break():
  global MAP
  for i in range(1,12):
    PS=(ps_run(Cps,dtc,10*i))
    if not 0<PS[0]<world[0]*40 or not 0<PS[1]<world[1]*40 or not 0<PS[2]<world[2]*40:
      break
    PS=psC(PS)
    if PS[1]>0:
      MAP[PS[1]][PS[2]][PS[0]]=0

def cube_set():
  global MAP
  PS=[]
  for i in range(1,12):
    PS.append(ps_run(Cps,dtc,10*i))
    if 0<PS[i-1][0]<world[0]*40 and 0<PS[i-1][1]<world[1]*40 and 0<PS[i-1][2]<world[2]*40:
      T=1
    else:
      T=0
  if T==1:
    for i in range(1,len(PS)):
      use=psC(PS[i])
      if MAP[use[1]][use[2]][use[0]]==1:
        u2=psC(PS[i-1])
        if MAP[u2[1]][u2[2]][u2[0]]==0 and u2!=psC(Cps):
          MAP[u2[1]][u2[2]][u2[0]]=1
          break

btk=ticks()
stk=ticks()
ft=ticks()

st=ticks()
while True:
  if ticks()-st>=(1000/Mvar[5]):
    st=ticks()
    Cps=drop()
    Cps=Jump()
    if fpsT>0:
      FPSv=(Mvar[5]/fpsT)
    if keyboard()&(1<<4) and ticks()-btk>=200:
      print("off")
      break
    if keyboard()&(1<<2) and dt[1]>-85:
      dt[1]=dt[1]-Mvar[3]*FPSv
    if keyboard()&(1<<12) and dt[1]<85:
      dt[1]=dt[1]+Mvar[3]*FPSv
    if keyboard()&(1<<7):
      dt[0]=dt[0]+Mvar[3]*FPSv
    if keyboard()&(1<<8):
      dt[0]=dt[0]-Mvar[3]*FPSv
    if keyboard()&(1<<5) and ticks()-btk>=150:
      cube_break()
      btk=ticks()
    elif keyboard()&(1<<0) and ticks()-btk>=150:
      cube_set()
      btk=ticks()
    elif keyboard()&(1<<13) and ticks()-btk>=150:
      menu()
      btk=ticks()
    if keyboard()&(1<<49) and ticks()-btk>=150 and Gjp[0]==0 and Gjp[2]==0:
      Gjp[0]=1
      Gjp[2]=1
      btk=ticks()
    Cps=move(Cps)
    dtc=dtcs(dt)    
    show()
    fpsT=(1000/(ticks()-ft))
    ft=ticks()

#KMAT 2026