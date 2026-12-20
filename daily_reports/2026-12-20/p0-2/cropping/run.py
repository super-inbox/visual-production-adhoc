from pathlib import Path
import urllib.request as u,base64,json,hashlib,time,os,concurrent.futures
k=os.environ['GEMINI_API_KEY']
out=Path('.')
def run(tag):
 if (out/(tag+'.json')).exists():return
 fs=[next(Path('..').glob('ref'+tag[1]+'.*')),Path({'A':'../garment.jpeg','B':'isolated.jpg','C':'../crop.jpg'}[tag[0]])]
 prompt=json.load(open('../../run.json'))['prompt']
 model='gemini-nano-banana-3'
 body={'model':model,'store':False,'input':[{'type':'text','text':prompt}]+[{'type':'image','mime_type':'image/webp' if f.suffix=='.webp' else 'image/jpeg','data':base64.b64encode(f.read_bytes()).decode()} for f in fs]}

 t=time.time()
 try:
  d=json.load(u.urlopen(u.Request('https://generativelanguage.googleapis.com/v1beta/interactions',data=json.dumps(body).encode(),headers={'x-goog-api-key':k,'Content-Type':'application/json'}),timeout=150))
 except u.HTTPError as e:print(e.code,json.loads(e.read())['error']['message'][:280]);raise SystemExit(1)
 def scan(o):
  if isinstance(o,list):
   for x in o:yield from scan(x)
  if isinstance(o,dict):
   if o.get('type')=='image' and o.get('data'):yield base64.b64decode(o['data'])
   for x in o.values():yield from scan(x)
 imgs=list(scan(d));print(tag,len(imgs),d.get('status'),flush=True)
 if imgs:
  b=imgs[-1];name=tag+('.png' if b.startswith(b'\x89PNG') else '.jpg');(out/name).write_bytes(b)
  (out/(tag+'.json')).write_text(json.dumps(dict(model=model,prompt=prompt,inputs=[{'path':str(f),'sha256':hashlib.sha256(f.read_bytes()).hexdigest()} for f in fs],output=name,sha256=hashlib.sha256(b).hexdigest(),seconds=round(time.time()-t,1),usage=d.get('usage'),store=False),indent=2)+'\n')

with concurrent.futures.ThreadPoolExecutor(3) as pool:
 list(pool.map(run,[a+str(i) for i,order in enumerate(['ABC','BCA','CAB','ACB','BAC'],1) for a in order]))
