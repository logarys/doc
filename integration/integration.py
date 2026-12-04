import json,time,urllib.request,urllib.error,urllib.parse,uuid,datetime
env=dict(x.strip().split('=',1) for x in open('.env') if '=' in x)
I='http://127.0.0.1:18300'; S='http://127.0.0.1:18301'; C='http://127.0.0.1:18302'; U='http://127.0.0.1:18380'; N='http://127.0.0.1:18322'
suffix=uuid.uuid4().hex[:8]
rows=[]
def call(base,path,method='GET',body=None,token=None,headers=None):
 h={'Content-Type':'application/json',**(headers or {})}
 if token: h['Authorization']='Bearer '+token
 req=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers=h,method=method)
 try:
  with urllib.request.urlopen(req,timeout=4) as r: status=r.status; raw=r.read()
 except urllib.error.HTTPError as e: status=e.code; raw=e.read()
 try: data=json.loads(raw)
 except ValueError: data=raw.decode(errors='replace')
 return status,data
def record(name,ok,detail):
 rows.append({'test':name,'passed':bool(ok),'detail':detail})
 print(('PASS' if ok else 'FAIL')+' '+name+': '+str(detail),flush=True)
def status(name,result,expected):
 s,b=result
 record(name,s in expected,'HTTP '+str(s))
 return s,b
def pipeline(kind):
 sid='audit-'+kind+'-'+suffix
 parser={'type':kind}
 if kind=='regex': parser['pattern']='^(?<level>[A-Z]+) (?<message>.*)$'
 return {'id':sid,'source':sid,'enabled':True,'parser':parser,'defaults':{'source':sid,'host':'precision-test','service':'audit','env':'test'},'publish':{'subject':'logs.'+sid+'.normalized'},'security':{'mode':'header','token':env['PIPELINE_TOKEN']}}
def headers(): return {'X-token':env['PIPELINE_TOKEN']}
s,a=status('Admin login',call(C,'/auth/login','POST',{'email':'audit@logarys.local','password':env['ADMIN_PASSWORD']}),[200,201])
jwt=a.get('accessToken') if isinstance(a,dict) else None
status('Invalid login',call(C,'/auth/login','POST',{'email':'audit@logarys.local','password':'invalid'}),[401,403])
status('Anonymous logs blocked',call(C,'/logs'),[401,403])
status('Anonymous storage blocked',call(S,'/pipelines'),[401,403])
status('Anonymous ingestor config blocked',call(I,'/pipelines'),[401,403])
status('Admin profile',call(C,'/users/me',token=jwt),[200])
status('Storage health',call(S,'/observability/health',token=env['API_TOKEN']),[200])
status('UI login HTTP',call(U,'/login'),[200])
s,b=call(U,'/runtime-env.js'); record('UI API runtime config',s==200 and C in b,'HTTP '+str(s))
p=pipeline('raw')
p['id']=p['source']='console-'+suffix
p['defaults']['source']=p['source']
p['publish']['subject']='logs.'+p['source']+'.normalized'
s,b=status('Console pipeline create',call(C,'/pipelines','POST',p,token=jwt),[200,201])
time.sleep(1.0)
status('Console pipeline ingestion',call(I,'/ingest/'+p['source'],'POST',{'raw':'console-'+suffix},headers=headers()),[200,201])
for kind in ['raw','regex','json','loki']:
 p=pipeline(kind); sid=p['id']
 s,b=status(kind+' pipeline create via ingestor',call(I,'/pipelines','POST',p,token=env['INGESTOR_TOKEN']),[200,201])
 if s not in (200,201): continue
 s,b=call(S,'/pipelines/'+sid,token=env['API_TOKEN'])
 record(kind+' pipeline persisted',s==200 and b.get('id')==sid,'HTTP '+str(s))
 time.sleep(.65)
 marker='audit-'+kind+'-'+suffix
 if kind=='raw': body={'raw':marker}
 elif kind=='regex': body={'raw':'ERROR '+marker}
 elif kind=='json': body={'raw':json.dumps({'message':marker,'level':'ERROR','timestamp':datetime.datetime.now(datetime.timezone.utc).isoformat()})}
 else: body={'streams':[{'stream':{'job':'audit'},'values':[[str(time.time_ns()),'level=error msg="'+marker+'"']]}]}
 status(kind+' invalid token blocked',call(I,'/ingest/'+sid,'POST',body,headers={'X-token':'invalid'}),[401,403])
 t=time.monotonic()
 s,b=status(kind+' ingestion accepted',call(I,'/ingest/'+sid,'POST',body,headers=headers()),[200,201])
 if s not in (200,201): continue
 if kind!='loki': record(kind+' normalized message',b.get('normalizedLog',{}).get('message')==marker,'level='+str(b.get('normalizedLog',{}).get('level')))
 found=False
 for _ in range(12):
  s,b=call(C,'/logs?'+urllib.parse.urlencode({'pipelineId':sid,'query':marker,'limit':100}),token=jwt)
  if s==200 and any(marker in json.dumps(x) for x in b.get('items',[])): found=True; break
  time.sleep(.25)
 record(kind+' end-to-end search',found,'HTTP '+str(s)+'; latency '+str(round(time.monotonic()-t,2))+' s; count='+str(b.get('count') if isinstance(b,dict) else '?'))
 if kind=='regex':
  s,b=call(C,'/logs?'+urllib.parse.urlencode({'filter':'level==ERROR;message=contains='+marker}),token=jwt)
  record('RSQL search',s==200 and any(marker in json.dumps(x) for x in b.get('items',[])),'HTTP '+str(s)+'; count='+str(b.get('count') if isinstance(b,dict) else '?'))
  status('Disable pipeline',call(S,'/pipelines/'+sid+'/disable','POST',{},token=env['API_TOKEN']),[200,201])
  time.sleep(.8)
  status('Disabled ingestion rejected',call(I,'/ingest/'+sid,'POST',body,headers=headers()),[403,409])
s,b=call(N,'/jsz?streams=true&consumers=true')
record('JetStream stream and consumer',s==200 and b.get('streams',0)>=1 and b.get('consumers',0)>=1,'streams='+str(b.get('streams'))+' consumers='+str(b.get('consumers'))+' messages='+str(b.get('messages')))
status('Unknown pipeline HTTP status',call(I,'/pipelines/nonexistent-'+suffix+'/disable','POST',{},token=env['INGESTOR_TOKEN']),[404])
json.dump({'suffix':suffix,'rows':rows},open('results/integration.json','w'),indent=2)
print('SUMMARY',sum(r['passed'] for r in rows),len(rows),flush=True)

raise SystemExit(0 if all(r["passed"] for r in rows) else 1)
