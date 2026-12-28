import json,random,sys,tempfile,subprocess,copy,hashlib
from pathlib import Path
from fractions import Fraction
R=random.Random(290);mode=sys.argv[1];script=Path(sys.argv[2]);out=Path(sys.argv[3]); verdicts=[]
with tempfile.TemporaryDirectory() as tmp:
 p=Path(tmp)/'manifest.json'
 for i in range(40):
  if mode=='codex':
   a,b,c=R.randint(1,31),R.randint(1,31),R.randint(1,31)
   vals={'A':a,'B':b,'C':c,'AB':a*b,'D':a*a*b*c}; items=[('D',{'product':['AB','A','C']}),('AB',{'product':['A','B']}),('A',a),('B',b),('C',c)];R.shuffle(items)
   good={'parameters':dict(items),'arrays':[{'name':'signal','expected':['D','AB',1],'observed':[a*a*b*c,a*b,1]},{'name':'scalar','expected':[],'observed':[]}]}
   controls=[('PASS',good),('REVIEW',copy.deepcopy(good)),('FAIL',copy.deepcopy(good)),('FAIL',copy.deepcopy(good)),('FAIL',copy.deepcopy(good)),('FAIL',copy.deepcopy(good))]
   controls[1][1]['arrays'][0].pop('observed');controls[2][1]['arrays'][0]['observed'][0]+=1;controls[3][1]['parameters']['A']={'product':['D']};controls[4][1]['arrays'][0]['observed'].append(1);controls[5][1]['arrays'][0]['expected'][0]='missing'
   expected_codes={'PASS':0,'FAIL':1,'REVIEW':2}
  else:
   a,b,c=R.randint(1,1000000),R.randint(1,1000000),R.randint(1,1000000)
   def dec(n): return str(n//10**6)+'.'+f'{n%10**6:06d}'
   w=[a,b,c];good={'schema_version':1,'groups':[{'id':'G','target':dec(sum(w)),'expected_members':['a','b','c'],'weights':[{'id':k,'weight':dec(v)} for k,v in zip('abc',w)]}]}
   assert sum(map(Fraction,[x['weight'] for x in good['groups'][0]['weights']]))==Fraction(good['groups'][0]['target'])
   controls=[('PASS',good),('REVIEW',copy.deepcopy(good)),('FAIL',copy.deepcopy(good)),('FAIL',copy.deepcopy(good)),('REVIEW',copy.deepcopy(good)),('FAIL',copy.deepcopy(good))]
   controls[1][1]['groups'][0]['weights'].pop();controls[2][1]['groups'][0]['target']=dec(sum(w)+1);controls[3][1]['groups'][0]['weights'][0]['weight']=dec(sum(w)+1);controls[3][1]['groups'][0]['weights'].pop();controls[4][1]['groups'][0]['target']=None;controls[5][1]['groups'][0]['weights'][0]['id']='unknown'
   expected_codes={'PASS':0,'REVIEW':1,'FAIL':2}
  for j,(status,doc) in enumerate(controls):
   p.write_text(json.dumps(doc));q=subprocess.run([sys.executable,str(script),str(p)],capture_output=True,text=True,timeout=5);r=json.loads(q.stdout);assert r['status']==status and q.returncode==expected_codes[status],(i,j,r,q.returncode,status)
   if mode=='codex' and status=='PASS':assert r['parameters']==vals
   if mode=='claude' and status=='PASS':assert Fraction(r['groups'][0]['known_sum'])==sum(map(Fraction,[x['weight'] for x in doc['groups'][0]['weights']]))
   verdicts.append({'i':i,'j':j,'status':status,'sha256':hashlib.sha256(q.stdout.encode()).hexdigest()})
out.write_text('\n'.join(json.dumps(x,sort_keys=True) for x in verdicts)+'\n');print(mode,len(verdicts),'actual subprocess cases passed')
