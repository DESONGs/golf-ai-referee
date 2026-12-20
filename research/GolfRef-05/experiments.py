from time import perf_counter as clock
t0=clock()
from case import *
verify()
import torch,ultralytics,json
from ultralytics import YOLO,FastSAM
torch.set_num_threads(4)
torch.set_num_interop_threads(1)
print('import',clock()-t0)
t=clock()
ball=YOLO(work/'golfballyolov8n.pt')
seg=FastSAM(work/'FastSAM-s.pt')
print('load',clock()-t)
t=clock()
fs=decode(sorted(set(uni+extra)))
print('read',clock()-t)
probes=[0,44,87,116,145,160,163,174,181,189,203,269,305,320,338,349]
def detect(f,sz=640,tile=0):
 out=[];bb=[];scores=[];loc=[]
 if tile==0:
  imgs=[f];loc=[(0,0)]
 else:
  import math
  nx=math.ceil((720-tile)/(.8*tile))+1
  ny=math.ceil((1280-tile)/(.8*tile))+1
  loc=[(x,y) for y in np.linspace(0,1280-tile,ny,dtype=int) for x in np.linspace(0,720-tile,nx,dtype=int)]
  imgs=[f[y:y+tile,x:x+tile] for x,y in loc]
 for im,(x,y) in zip(imgs,loc):
  result=ball.predict(im,imgsz=sz,device='cpu',conf=.01,iou=.5,max_det=40,verbose=False)[0]
  for l,t,r,b,sc,cls in result.boxes.data.tolist():
   bb.append([int(x)+l,int(y)+t,r-l,b-t]);scores.append(sc)
 if bb:
  for idx in cv.dnn.NMSBoxes(bb,scores,.01,.45):
   out.append([round(n,4) for n in (*bb[idx],scores[idx])])
 return len(imgs),out
def segment(f,sz):
 return seg.predict(f,device='cpu',imgsz=sz,conf=.25,iou=.9,retina_masks=True,verbose=False)[0]
if __name__=='__main__':
 for sz,til in [(640,0),(1024,0),(640,480),(1024,480),(640,320)]:
  tic=clock()
  n,_=detect(fs[0],sz,til)
  print('warm',sz,til,n,clock()-tic)
  out={}
  for i in uni+[163,181]:
   tic=clock()
   n,boxes=detect(fs[i],sz,til)
   out[i]={'ms':(clock()-tic)*1000,'boxes':boxes,'n':n}
  print(sz,til,n,'sum',round(sum(out[i]['ms'] for i in uni),1),'med',round(np.median([out[i]['ms'] for i in uni]),1),'dets',[(i,out[i]['boxes'][:2]) for i in out if out[i]['boxes']][:20])
  json.dump(out,open(work/f'ball-{sz}-{til}.json','w'))
 for sz in [640,1024]:
  tic=clock();segment(fs[0],sz);print('warmseg',clock()-tic)
  out={}
  for i in probes:
   tic=clock()
   r=segment(fs[i],sz)
   masks=r.masks.data.cpu().numpy().astype('uint8') if r.masks else np.zeros([0,1280,720],'uint8')
   out[i]={'ms':(clock()-tic)*1000,'boxes':r.boxes.data.numpy().round(4).tolist()}
   np.savez_compressed(work/f'seg{sz}-{i}.npz',m=np.packbits(masks,axis=-1))
  print('seg',sz,np.median([s['ms'] for s in out.values()]),[(i,len(out[i]['boxes'])) for i in out])
  json.dump(out,open(work/f'seg{sz}.json','w'))
