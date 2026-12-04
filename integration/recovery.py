exec(open('integration.py').read().split("s,a=status('Admin login'")[0])
import subprocess
s,b=call(C,'/auth/login','POST',{'email':'audit@logarys.local','password':env['ADMIN_PASSWORD']})
jwt=b['accessToken']
p=pipeline('raw'); sid=p['id']
s,b=status('Recovery pipeline created',call(I,'/pipelines','POST',p,token=env['INGESTOR_TOKEN']),[200,201])
if s in (200,201):
 time.sleep(1)
 subprocess.run(['docker','compose','stop','storage-manager'],check=True)
 try:
  accepted=0
  for i in range(10):
   s,b=call(I,'/ingest/'+sid,'POST',{'raw':'recovery-'+suffix+'-'+str(i)},headers=headers())
   accepted+=s in (200,201)
  record('JetStream ingestion while test storage offline',accepted==10,str(accepted)+'/10')
 finally:
  subprocess.run(['docker','compose','start','storage-manager'],check=True)
 found=0
 for _ in range(40):
  s,b=call(C,'/logs?'+urllib.parse.urlencode({'pipelineId':sid,'limit':100}),token=jwt)
  if s==200: found=b.get('count',0)
  if found>=10: break
  time.sleep(.5)
 record('Backlog recovered after test storage restart',found==10,str(found)+'/10')
json.dump(rows,open('results/recovery.json','w'),indent=2)

raise SystemExit(0 if all(r["passed"] for r in rows) else 1)
