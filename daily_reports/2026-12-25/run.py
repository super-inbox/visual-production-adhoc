"""Verify inputs offline. --live sends missing cells to Gemini, --check verifies results."""
from pathlib import Path
import sys,json,io,time,concurrent.futures
from PIL import Image
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parents[1]/'production'))
from pipeline import generate,sha,save
tasks=json.loads((D/'tasks.json').read_text())
def run(job):
 t,g,n=job
 name=t['id']+'-'+g+str(n)
 paths=[Path(sys.argv[1])/x['path'] for x in t['inputs']]
 for x,p in zip(t['inputs'],paths):
  if sha(p)!=x['sha256']:raise ValueError(str(p))
 receipt=D/'outputs'/(name+'.json')
 request=dict(engine='gemini-nano-banana-3',instruction=t[g],inputs=t['inputs'])
 if receipt.exists():
  r=json.loads(receipt.read_text())
  if r['request']!=request or sha(receipt.parent/r['file'])!=r['sha256']:raise ValueError(name)
  with Image.open(receipt.parent/r['file']) as im:
   im.load()
   if list(im.size)!=r['size']:raise ValueError(name)
  return
 if '--live' not in sys.argv:
  if '--check' in sys.argv: raise ValueError('missing '+name)
  return
 start=time.monotonic()
 try:
  data,usage=generate(request,paths)
  im=Image.open(io.BytesIO(data));im.load()
  path=receipt.with_suffix({'JPEG':'.jpg','PNG':'.png'}[im.format])
  path.write_bytes(data)
  save(receipt,dict(request=request,file=path.name,sha256=sha(path),seconds=round(time.monotonic()-start,2),size=im.size,usage=usage))
  print(name,im.size,flush=True)
 except Exception as e:
  print(name,type(e).__name__,getattr(e,'code',''),flush=True)
  raise
if __name__=='__main__':
 (D/'outputs').mkdir(exist_ok=True)
 jobs=[(t,g,n) for n in (1,2,3) for i,t in enumerate(tasks) for g in ('AB' if (i+n)%2 else 'BA')]
 assert len({t['id'] for t in tasks})==len(tasks)>0 and all(t['B'].startswith(t['A']) for t in tasks)
 run(jobs[0])
 with concurrent.futures.ThreadPoolExecutor(4) as pool:list(pool.map(run,jobs[1:]))
 print('Checked',len(jobs),'cells')
