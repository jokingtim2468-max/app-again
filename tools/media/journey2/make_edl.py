# Writes edl-9x16.json and edl-16x9.json (the declarative cuts). Timings come from raw/<fmt>/<clip>/marks.json.
import json
URL='gulfside.jokingtim2468.workers.dev'
CAP={'inbox':'One email with *your demo*','demo':'Designed around *your business*','home':'See it *before you pay*',
     'work':'*24 sample sites* to explore','chat':'Edits included *on every plan*','pay':'Pay only *if you go live*'}
URLS={'inbox':'mail.example/inbox','demo':URL+'/demo/golden-pups/','home':URL+'/','work':URL+'/work.html','chat':URL+'/demo/golden-pups/','pay':URL+'/pay.html'}
def build(fmt):
  P=fmt=='9x16';W,H=(1080,1920) if P else (1920,1080);ext='mp4' if P else 'webm'
  cuts={'9x16':[('inbox','inbox',0.0,3.2,1.5),('demo','demo',6.0,10.3,1.7),('home','home',3.5,6.4,1.5),('work','home',6.7,10.8,1.6),('chat','chat',2.2,6.2,1.5),('pay','pay',2.0,6.2,1.4)],
        '16x9':[('inbox','inbox',0.5,3.3,1.4),('demo','demo',2.6,7.0,1.8),('home','home',3.5,6.6,1.5),('work','home',6.6,11.0,1.7),('chat','chat',2.3,6.3,1.5),('pay','pay',1.6,6.0,1.5)]}[fmt]
  segs=[];t=1.4
  for sid,clip,a,b,sp in cuts:
    segs.append(dict(id=sid,clip=f'raw/{fmt}/{clip}/clip.{ext}',**{'in':a,'out':b},speed=sp,start=round(t,3),url=URLS[sid]));t+=(b-a)/sp
  payEnd=t;endT=round(payEnd+1.3,3);dur=round(endT+2.8,3)
  pay=segs[-1];tap=json.load(open(f'raw/{fmt}/pay/marks.json'));tp=dict(tap)['tapplus'];ptap=round(pay['start']+(tp-pay['in'])/pay['speed']+0.15,3)
  ov=[dict(type='hook',t0=-0.4,t1=1.55,stagger=0.12,lines=['Your','website.','*Built','before you pay.'] if P else ['Your website.','*Built before you pay.'],size=[140,140,112,78] if P else [140,96],top=[540,690,880,1020] if P else [330,500])]
  for s in segs:
    d=(s['out']-s['in'])/s['speed'];ov.append(dict(type='caption',t0=round(s['start']+0.15,3),t1=round(s['start']+d-0.05,3),text=CAP[s['id']],size=52 if P else 50,y=1520 if P else 940))
  c=[s for s in segs if s['id']=='chat'][0];ov.append(dict(type='tag',t0=c['start']+.1,t1=c['start']+(c['out']-c['in'])/c['speed']-.05,text='Chat panel: concept',x=540 if P else 80,y=280 if P else 60,center=P))
  ov.append(dict(type='price',t0=ptap,t1=endT+0.05,badge='Founding price',plan='Plus',setup='$325',note='setup, normally',was='$650',monthly='$55 a month',x=0 if P else 520,y=330 if P else 40))
  ov.append(dict(type='end',t0=endT,logo='img/vanside-icon-600.png',name='Vanside',url=URL,sub='See your finished site<br>before you pay' if P else 'See your finished site before you pay'))
  s0=0.88 if P else 0.74
  K=[dict(t=0.9,x=0,y=H*0.9,s=s0*.8,rx=40,ry=-18,rz=-4),dict(t=1.6,x=0,y=0,s=s0,rx=4,ry=-7,rz=0)]
  for i,s in enumerate(segs[1:]):K.append(dict(t=s['start'],x=0,y=0,s=s0,rx=3 if i%2 else 5,ry=6 if i%2 else -6,rz=0))
  K+= [dict(t=payEnd-0.2,x=0,y=0,s=s0,rx=4,ry=5,rz=0),dict(t=payEnd+0.6,x=0,y=H*0.95,s=s0*.8,rx=-35,ry=18,rz=5)]
  if not P:K[0]['y']=0;K[0]['x']=-W*1.1;K[-1].update(y=0,x=-W*1.1)
  return dict(fmt=fmt,W=W,H=H,fps=30,duration=dur,whip=0.26,device=dict(type='phone' if P else 'browser',sw=786 if P else 1920,sh=1704 if P else 1080),segments=segs,transform=K,overlays=ov)
for f in ['9x16','16x9']:
  E=build(f);json.dump(E,open(f'edl-{f}.json','w'),indent=1);print(f,E['duration'])
