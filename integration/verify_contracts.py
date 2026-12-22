exec(open('integration.py').read().split("s,a=status('Admin login'")[0])
s,b=call(C,'/auth/login','POST',{'email':'audit@logarys.local','password':env['ADMIN_PASSWORD']})
jwt=b['accessToken']
s,b=call(S,'/pipelines','POST',pipeline('loki'),token=env['API_TOKEN'])
record('Storage accepts Loki schema',s in (200,201),'HTTP '+str(s)+' '+str(b.get('message',''))[:180])
demo=pipeline('raw')
demo['name']='Console '+suffix
s,b=call(C,'/pipelines','POST',demo,token=jwt)
record('Console accepts UI schema',s in (200,201),'HTTP '+str(s)+' '+str(b.get('message',''))[:180])
if s in (200,201):
    # Console stores UI metadata alongside the runtime settings validated by Storage.
    path='/pipelines/'+demo['id']
    publish={'subject':'logs.updated-'+suffix+'.normalized'}
    api=env['API_TOKEN']
    status('Patch Console pipeline in Storage',call(S,path,'PATCH',{'publish':publish},token=api),[200])
    for action,enabled in [('disable',False),('enable',True)]:
        status('Storage '+action,call(S,path+'/'+action,'POST',{},token=api),[200,201])
        code,saved=call(C,path,token=jwt)
        record('Console observes '+action,code==200 and saved.get('enabled') is enabled,'HTTP '+str(code))
    status('Reject metadata overwrite',call(S,path,'PATCH',{'name':'overwritten'},token=api),[400])
    code,saved=call(C,path,token=jwt)
    record('Preserve Console metadata and credentials',code==200 and
           saved.get('name')==demo['name'] and saved.get('security')==demo['security'] and
           saved.get('publish')==publish,'HTTP '+str(code))
status('Metrics protected',call(S,'/metrics'),[401,403])
status('Metrics authenticated',call(S,'/metrics',token=env['API_TOKEN']),[200])
s,b=call(C,'/query/convert','POST',{'query':'unknownField==abc'},token=jwt)
record('Reject unknown RSQL field',s in (400,422),'HTTP '+str(s))
s,b=call(S,'/storage/collections',token=env['API_TOKEN'])
record('Collection registry',s==200,'HTTP '+str(s))
json.dump(rows,open('results/contracts.json','w'),indent=2)

raise SystemExit(0 if all(r["passed"] for r in rows) else 1)
