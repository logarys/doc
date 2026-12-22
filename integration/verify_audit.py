"""Regression suite for the isolated integration stack. Never run on production."""
exec(open('integration.py').read().split("s,a=status('Admin login'")[0])
from statistics import median

def require(result, *expected):
    code, body = result
    assert code in expected, (code, expected)
    return body

def signed(path, method='GET', data=None, token=None):
    return require(call(C,path,method,data,token=token or jwt),200,201)

def send(index, date, marker, key):
    line = dict(message=marker+str(index),level='error',timestamp=date,email='person@example.test',
                data=dict(orderId='sample',args=['private-argument'],password='private-value'))
    return require(call(I,'/ingest/checkout-audit','POST',{'raw':json.dumps(line)},headers={
        **headers(),'Idempotency-Key':key}),200,201)

def visible(marker, count, **kw):
    for _ in range(120):
        result=signed('/logs?'+urllib.parse.urlencode(dict(q=marker,level='error',**kw)))
        if result['count'] == count:
            return result
        time.sleep(.025)
    raise AssertionError((marker,count,result['count']))

jwt=require(call(C,'/auth/login','POST',{'email':'audit@logarys.local','password':env['ADMIN_PASSWORD']}),200,201)['accessToken']
p=pipeline('json')
p.update(id='checkout-audit',source='checkout-audit',defaults={'source':'checkout-audit'},publish={'subject':'logs.checkout-audit.normalized'})
signed('/pipelines','POST',p)
assert signed('/maintenance/reload-pipelines','POST',{})['result']['reloaded']
marker='regression-'+suffix+'-'
now=datetime.datetime.now(datetime.timezone.utc)
stamp=lambda days:(now-datetime.timedelta(days=days)).isoformat(timespec='milliseconds').replace('+00:00','Z')
for index in range(10):
    key=marker+str(index)
    first=send(index,stamp(4 if index==0 else 0),marker,key)
    assert first['normalizedLog']['level']=='ERROR'
    assert first['eventId']==send(index,stamp(4 if index==0 else 0),marker,key)['eventId']
found=visible(marker,10)
assert all(secret not in json.dumps(found) for secret in ['person@example.test','private-argument','private-value'])
visible(marker,1,**{'from':stamp(5),'to':stamp(3)})
visible(marker,10,**{'from':stamp(5)})
for route in ['by-type','by-host','by-source','progression']:
    groups=signed('/reports/errors/'+route+'?pipelineId=checkout-audit')
    assert sum(group['count'] for group in groups)==10,route
print('10 unique errors, 4/4 reports, lowercase filter, late delivery and redaction passed')
reader={'name':'Scoped','email':'limited-'+suffix+'@example.test','password':env['ADMIN_PASSWORD'],'pipelineIds':['checkout-audit']}
uid=signed('/users','POST',reader)['id']
limited=signed('/auth/login','POST',reader)['accessToken']
result=signed('/logs',token=limited)
assert result['count']==10 and all(item['pipelineId']=='checkout-audit' for item in result['items'])
assert not signed('/logs?pipelineId=unrelated',token=limited)['items']
signed('/users/'+uid,'PATCH',{'pipelineIds':[]})
assert signed('/reports/errors/by-source',token=limited)==[]
assert signed('/logs',token=limited)['count']==0
signed('/auth/logout','POST',{},limited)
require(call(C,'/users/me',token=limited),401)
assert signed('/maintenance/reindex','POST',{})['scope']=='storage'
print('Scopes, revocation and synchronous reindex passed')
elapsed=[]; ack=[]
for n in range(20):
    key='timing-'+suffix+'-'+str(n)+'-'
    t=time.monotonic()
    send(n,stamp(0),key,key)
    ack.append(round(1000*(time.monotonic()-t),1))
    visible(key,1)
    elapsed.append(round(1000*(time.monotonic()-t),1))
    time.sleep(.08)
print('20 samples (ms), p95 HTTP',sorted(ack)[18],'p95 searchable',sorted(elapsed)[18],'median',median(elapsed))
id=uuid.uuid4().hex
key=env['MARKER_TOKEN']
require(call(C,'/health/marker/'+id),401)
for _ in range(2):
 require(call(I,'/ingest/checkout-audit','POST',{'raw':json.dumps({'level':'INFO','message':'logarys-probe-'+id,'eventId':id}),'eventId':id},headers=headers()),201)
time.sleep(.6)
assert signed('/health/marker/'+id,token=key)['count']==1
metricsKey=env['METRICS_TOKEN']
require(call(S,'/metrics',token=metricsKey),200)
require(call(S,'/pipelines',token=metricsKey),401)
print("Marker count and scoped scrape credentials passed")
