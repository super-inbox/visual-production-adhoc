from pathlib import Path
import sys,json,base64,random,mimetypes
D=Path(__file__).resolve().parent
def inline(p):
 return 'data:'+mimetypes.guess_type(str(p))[0]+';base64,'+base64.b64encode(p.read_bytes()).decode()
tasks=json.loads((D/'tasks.json').read_text())
for t in tasks:
 t['refs']=[inline(Path(sys.argv[1])/r['path']) for r in t['inputs']]
 t['rows']=[]
 for g in 'AB':
  for i in '123':
   key=t['id']+'-'+g+i
   r=json.loads((D/'outputs'/(key+'.json')).read_text())
   t['rows'].append(dict(key=key,size=r['size'],sha256=r['sha256'],src=inline(D/'outputs'/r['file'])))
 random.Random(t['id']+'1225').shuffle(t['rows'])
(D/'inspection.html').write_text((D/'sheet.html').read_text().replace('__DATA__',json.dumps(tasks,ensure_ascii=False).replace('<',r'\u003c')))
