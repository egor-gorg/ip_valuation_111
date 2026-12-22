import json, subprocess, pathlib, math, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
BIN = ROOT / 'build' / 'ip_calc'
if sys.platform == 'win32': BIN = ROOT / 'build' / 'Release' / 'ip_calc.exe'
BASE = dict(additional_revenue=1000000, useful_life=5, royalty_rate=.15, discount_rate=.1, risk_factor=.3)
def data(**changes): return json.dumps(BASE | changes)
def expected(d):
    a=d['additional_revenue']*d['royalty_rate']*(1-d['risk_factor'])
    r=d['discount_rate']; n=d['useful_life']
    npv=a*(1-(1+r)**(-n))/r
    return npv*(1-d['risk_factor']),npv
CASES = [
 ('control_1',data(),True),
 ('control_2',data(additional_revenue=500000,useful_life=7,royalty_rate=.12,discount_rate=.08,risk_factor=.25),True),
 ('zero_revenue',data(additional_revenue=0),True),
 ('max_revenue',data(additional_revenue=10**12),True),
 ('min_years',data(useful_life=1),True),
 ('max_years',data(useful_life=50),True),
 ('min_royalty',data(royalty_rate=.01),True),
 ('max_royalty',data(royalty_rate=.5),True),
 ('min_discount',data(discount_rate=.01),True),
 ('max_discount',data(discount_rate=1),True),
 ('min_risk',data(risk_factor=.1),True),
 ('max_risk',data(risk_factor=1),True),
 ('negative_revenue',data(additional_revenue=-1),False),
 ('fractional_years',data(useful_life=2.5),False),
 ('invalid_royalty',data(royalty_rate=.51),False),
 ('invalid_discount',data(discount_rate=0),False),
 ('invalid_risk',data(risk_factor=.09),False),
 ('missing_field',json.dumps({k:v for k,v in BASE.items() if k!='risk_factor'}),False),
 ('string_number',data(royalty_rate='0.15'),False),
 ('malformed_json',data()[:-1],False),
]
def run():
    results=[]
    for name,body,ok in CASES:
        p=subprocess.run([str(BIN)],input=body,text=True,capture_output=True)
        try:
            j=json.loads(p.stdout)
            if ok:
                d=json.loads(body); v,n=expected(d)
                passed=(p.returncode==0 and set(j)=={'ip_value','npv','royalty_rate','valuation_period'} and abs(float(j['ip_value'].split(': ')[1])-v)<=.011 and abs(float(j['npv'].split(': ')[1])-n)<=.011 and j['royalty_rate']==f"Ставка роялти: {100*d['royalty_rate']:.1f}%" and j['valuation_period']==f"Период оценки: {d['useful_life']} лет")
            else: passed=p.returncode==2 and isinstance(j.get('error'),str)
        except Exception: passed=False; j={'error':'unexpected output'}
        results.append({'name':name,'passed':passed,'result':j})
    return {'passed':sum(x['passed'] for x in results),'total':len(results),'tests':results}
if __name__=='__main__':
    r=run()
    for x in r['tests']: print(('PASS' if x['passed'] else 'FAIL'),x['name'])
    print(f"Result: {r['passed']}/{r['total']}")
    (ROOT/'tests'/'results.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
    sys.exit(r['passed']!=r['total'])
