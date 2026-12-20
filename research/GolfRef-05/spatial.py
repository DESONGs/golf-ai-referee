from case import *
import json, time
ann={58:[627,436],73:[418,457],87:[401,469],102:[406,528],116:[391,580],131:[397,631],145:[421,664],160:[471,763],163:[526,792],174:[676,831],181:[657,891],189:[571,852]}
def togray(seq):return [cv.cvtColor(seq[i],cv.COLOR_BGR2GRAY) for i in range(len(seq))]
def track(gray,idx,pt):
 results={idx:pt}
 for step in (-1,1):
  p=np.array(pt,dtype='float32').reshape(1,1,2)
  for j in range(idx+step,len(gray) if step==1 else -1,step):
   opts=dict(winSize=(21,21),maxLevel=3,criteria=(cv.TERM_CRITERIA_COUNT|cv.TERM_CRITERIA_EPS,25,.01))
   p2,ok,err=cv.calcOpticalFlowPyrLK(gray[j-step],gray[j],p,None,**opts)
   back,ok2,err2=cv.calcOpticalFlowPyrLK(gray[j],gray[j-step],p2,None,**opts)
   x,y=p2[0,0]
   if not(ok[0] and ok2[0]) or np.linalg.norm(back-p)>1.5 or err[0,0]>18 or x<3 or x>=717 or y<3 or y>=1277:break
   results[j]=[round(float(x),2),round(float(y),2)]
   p=p2
 return results
def align(gray,idx,end,startfrac,nskip):
 ht,wd=gray[0].shape
 H0=np.eye(3)
 stats=[];hs={idx:H0}
 for a in range(idx,end,nskip):
  b=min(a+nskip,end)
  roi=np.zeros_like(gray[a]);roi[round(startfrac*ht):ht-12,12:wd-12]=255
  p=cv.goodFeaturesToTrack(gray[a],maxCorners=420,qualityLevel=.004,minDistance=14,blockSize=7,mask=roi)
  args=dict(winSize=(31,31),maxLevel=4,criteria=(3,30,.01))
  p2,ok,err=cv.calcOpticalFlowPyrLK(gray[a],gray[b],p,None,**args)
  back,ok2,err2=cv.calcOpticalFlowPyrLK(gray[b],gray[a],p2,None,**args)
  valid=(np.linalg.norm(back-p,axis=-1)<1.5)&(ok==1)&(ok2==1)&(err<25)&(p2[:,:,0]>3)&(p2[:,:,0]<717)
  q=p[valid];q2=p2[valid]
  if len(q)<5:
   return hs, stats, ('few',a,len(q))
  H,inl=cv.findHomography(q,q2,cv.RANSAC,2.0,maxIters=2000)
  if H is None:return hs,stats, ('bad',a)
  n=int(inl.sum())
  stats.append([a,n,len(q),n/len(q)])
  H0=H@H0
  hs[b]=H0/H0[2,2]
 return hs,stats,None
def warp(Q,H):return cv.perspectiveTransform(np.array(Q,float).reshape((-1,1,2)),H.astype(float)).reshape(-1,2)
if __name__=='__main__':
 verify()
 gray=togray(decode(range(350)))
 out={}
 for i in [174,179]:
  v=json.load(open(work/'all.json'))[str(i)]['boxes'][0];x,y,w,h,_=v
  tic=time.perf_counter();tracks=track(gray,i,[x+w/2,y+h/2]);dur=time.perf_counter()-tic
  print('seed',i,'time',dur,'track',min(tracks),max(tracks),'manual error',[(j,round(float(np.linalg.norm(np.array(tracks[j])-p)),2)) for j,p in ann.items() if j in tracks])
  out[i]=tracks
 json.dump(out,open(work/'tracks.json','w'))
 cat=[]
 for frac in [.40,.50,.60,.70]:
  for step in [1,2,4]:
   t=time.perf_counter()
   hs,st,err=align(gray,174,349,frac,step)
   q=warp([ann[174]],hs[max(hs)])[0].round(2).tolist()
   stats=[min(x[1] for x in st),int(np.median([x[1] for x in st])),round(min(x[3] for x in st),2)]
   local=[(j,round(float(np.linalg.norm(warp([ann[174]],hs[j])[0]-p)),1)) for j,p in ann.items() if j!=174 and j in hs]
   cat.append(dict(roi=frac,step=step,duration=time.perf_counter()-t,stop=max(hs),end=q,stats=stats,err=err,local=local))
   print(cat[-1])
 json.dump(cat,open(work/'align.json','w'))
