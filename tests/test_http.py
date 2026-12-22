import json, urllib.request, urllib.error, sys
BASE='http://127.0.0.1:18081'; P='/api/v1.1'
def req(path,body=None,token=''):
    headers={'Authorization':'Bearer '+token} if token else {}
    if body is not None: headers['Content-Type']='application/json'
    r=urllib.request.Request(BASE+path,data=None if body is None else json.dumps(body).encode(),headers=headers)
    try:
        with urllib.request.urlopen(r) as x: return x.status,json.load(x)
    except urllib.error.HTTPError as x: return x.code,json.load(x)
def login(name): return req(P+'/auth/login',{'username':name,'password':name})[1]['token']
u=login('user1'); a=login('admin1'); o=login('owner1')
d=dict(additional_revenue=1000000,useful_life=5,royalty_rate=.15,discount_rate=.1,risk_factor=.3)
checks=[]
def check(name,actual,expected):
    ok=actual==expected; checks.append(ok); print(f'{"PASS" if ok else "FAIL"} {name}: {actual} (expected {expected})')
check('health',req('/health')[0],200)
check('bad password',req(P+'/auth/login',dict(username='user1',password='wrong'))[0],401)
check('anonymous calculation',req(P+'/works/calc-individual',d)[0],401)
check('user calculation',req(P+'/works/calc-individual',d,u)[0],200)
check('invalid data',req(P+'/works/calc-individual',d|{'risk_factor':0},u)[0],400)
check('history first result',req(P+'/works/history-individual',token=u)[1][0]['result']['ip_value'],'Стоимость ИС: 278622.83')
check('admin history isolation',req(P+'/works/history-individual',token=a)[1],[])
check('user admin denied',req(P+'/admin/run-tests-individual',token=u)[0],403)
check('anonymous admin denied',req(P+'/admin/run-tests-individual')[0],401)
check('admin tests',req(P+'/admin/run-tests-individual',token=a)[1]['passed'],20)
check('owner tests',req(P+'/admin/run-tests-individual',token=o)[1]['passed'],20)
check('user list forbidden',req(P+'/auth/users',token=u)[0],403)
check('admin list',req(P+'/auth/users',token=a)[0],200)
check('logout',req(P+'/auth/logout',{},u)[0],200)
check('revoked token',req(P+'/auth/profile',token=u)[0],401)
print(f'HTTP result: {sum(checks)}/{len(checks)}'); sys.exit(not all(checks))
