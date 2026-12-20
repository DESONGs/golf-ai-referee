import json, numpy as np
from pathlib import Path
from case import work
for sz in [640,1024]:
 path=work/f'seg{sz}.json'
 if not path.exists():continue
 s=json.load(open(path))
 print(sz,"wall ms:",[round(v['ms']) for v in s.values()],"med",np.median([v['ms'] for v in s.values()]))
 for i,pts in [(163,[(526,792),(526,812),(350,890),(618,668),(140,448)]),(174,[(676,831),(676,853),(350,890)]),(181,[(657,891),(657,915),(350,890)]),(349,[(97,626),(579,499),(360,780),(177,480),(90,655),(130,690),(480,592)])]:
  mask=np.unpackbits(np.load(work/f'seg{sz}-{i}.npz')['m'],axis=-1)
  print('frame',i,'masks',len(mask), 'areas',[m.sum().item() for m in mask[:15]])
  for x,y in pts:
   print(x,y,'->', [(j,round(s[str(i)]['boxes'][j][4],2),int(m.sum())) for j,m in enumerate(mask) if m[y,x]])
