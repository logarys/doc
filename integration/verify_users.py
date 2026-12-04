exec(open('integration.py').read().split("s,a=status('Admin login'")[0])
s,b=call(C,'/auth/login','POST',{'email':'audit@logarys.local','password':env['ADMIN_PASSWORD']})
jwt=b['accessToken']
email='audit-user-'+suffix+'@logarys.local'
s,b=status('Create isolated regular test user',call(C,'/users','POST',{'email':email,'name':'Audit User','password':env['ADMIN_PASSWORD'],'isAdmin':False,'isEnabled':True},token=jwt),[200,201])
if s in [200,201]:
 uid=b.get('id') or b.get('_id')
 s,b=call(C,'/auth/login','POST',{'email':email,'password':env['ADMIN_PASSWORD']})
 userjwt=b.get('accessToken')
 record('Regular user login',s in (200,201) and bool(userjwt),'HTTP '+str(s))
 if userjwt:
  status('Regular user logs access',call(C,'/logs',token=userjwt),[200])
  status('Regular user cannot administer users',call(C,'/users',token=userjwt),[403])
  status('Regular user cannot manage pipelines',call(C,'/pipelines','POST',pipeline('raw'),token=userjwt),[403])
  s,b=status('Regular user pipeline list',call(C,'/pipelines',token=userjwt),[200])
  record('Regular user summary redacts runtime configuration',s==200 and all('security' not in x and 'config' not in x for x in b),'safe projection')
  if uid:
   status('Disable isolated test user',call(C,'/users/'+str(uid)+'/disable','PATCH',{},token=jwt),[200,201])
   status('Disabled user JWT rejected',call(C,'/logs',token=userjwt),[401,403])
json.dump(rows,open('results/users.json','w'),indent=2)

raise SystemExit(0 if all(r["passed"] for r in rows) else 1)
