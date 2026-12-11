import json,re,math,numpy as np,pandas as pd
from collections import Counter
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.stats import spearmanr
import statsmodels.api as sm
import geonamescache as g
rng=np.random.default_rng(7)
C=json.load(open('county_cent.json'))['c']
pol=pd.read_pickle('pol.pkl'); op=json.load(open('op.json')); pr=json.load(open('pr.json'))
ST_ABBR={'Alabama':'AL','Alaska':'AK','Arizona':'AZ','Arkansas':'AR','California':'CA','Colorado':'CO','Connecticut':'CT','Delaware':'DE','District of Columbia':'DC','Florida':'FL','Georgia':'GA','Hawaii':'HI','Idaho':'ID','Illinois':'IL','Indiana':'IN','Iowa':'IA','Kansas':'KS','Kentucky':'KY','Louisiana':'LA','Maine':'ME','Maryland':'MD','Massachusetts':'MA','Michigan':'MI','Minnesota':'MN','Mississippi':'MS','Missouri':'MO','Montana':'MT','Nebraska':'NE','Nevada':'NV','New Hampshire':'NH','New Jersey':'NJ','New Mexico':'NM','New York':'NY','North Carolina':'NC','North Dakota':'ND','Ohio':'OH','Oklahoma':'OK','Oregon':'OR','Pennsylvania':'PA','Rhode Island':'RI','South Carolina':'SC','South Dakota':'SD','Tennessee':'TN','Texas':'TX','Utah':'UT','Vermont':'VT','Virginia':'VA','Washington':'WA','West Virginia':'WV','Wisconsin':'WI','Wyoming':'WY'}
def hav(lat1,lon1,lat2,lon2):
    lat1,lon1,lat2,lon2=map(np.radians,(lat1,lon1,lat2,lon2))
    a=np.sin((lat2-lat1)/2)**2+np.cos(lat1)*np.cos(lat2)*np.sin((lon2-lon1)/2)**2
    return 3958.8*2*np.arcsin(np.sqrt(a))
# --- places
cities=[v for v in g.GeonamesCache().get_cities().values() if v['countrycode']=='US' and v['admin1code'] in ST_ABBR.values()]
place={}
for v in cities:
    for nm in {v['name']}|{a for a in v['alternatenames'] if a.isascii()}:
        k=(nm.lower(),v['admin1code'])
        if k not in place or v['population']>place[k][2]: place[k]=(v['latitude'],v['longitude'],v['population'])
def clean(t):
    t=re.sub(r'^(City|Town|Village|Borough|Township) of ','',t.strip(),flags=re.I)
    return re.sub(r'\s+(Township|Charter Township|city|City)$','',t)
res=[]; nt=nc=0
for _,r in pol.iterrows():
    toks=[t.strip() for t in r.locality.split(',')]
    ab=ST_ABBR[r.state]; lat=lon=None; kind='county'
    first=toks[0]
    if not re.search(r'(County|Counties|Parish|Borough)$',first,flags=re.I) and (clean(first).lower(),ab) in place and r.fips:
        lat,lon,_=place[(clean(first).lower(),ab)]; kind='town'
    if lat is None:
        if not r.fips: continue
        c=C[r.fips[0]]; lat,lon=c['lat'],c['lon']
    nt+=kind=='town'; nc+=kind=='county'
    res.append(dict(loc=r.locality.split(',')[0] if kind=='town' else r.locality,st=ab,t=r.type,d=r.date,lat=lat,lon=lon,kind=kind))
R=pd.DataFrame(res)
print('places before collapse',len(R),'town',nt,'county',nc,'missing date',(R.d=='').sum())
rank={'Ban':2,'Moratorium':1,'Zoning & siting rules':0}
R['k']=R['loc']+'|'+R.st
rows=[]
for k,gp in R.groupby('k'):
    gp=gp.sort_values('d'); best=gp.sort_values(by='t',key=lambda s:s.map(rank),ascending=False).iloc[0]
    e=gp.iloc[0].to_dict(); e['t']=best.t; e['n']=len(gp); rows.append(e)
R=pd.DataFrame(rows).reset_index(drop=True)
print('collapsed places',len(R))
# --- hubs
O=pd.DataFrame(op); n=len(O)
D=np.array([[hav(O.lat[i],O.lon[i],O.lat[j],O.lon[j]) for j in range(n)] for i in range(n)]) if n<700 else None
A=coo_matrix((D<=25)); ncomp,lab=connected_components(A,directed=False)
O['h']=lab
sizes=Counter(lab); big=[(h,c) for h,c in sizes.most_common() if c>=12]
hubs=[]
for h,c in big:
    sub=O[O.h==h]; cty=Counter(zip(sub.c,sub.s)).most_common(1)[0][0]
    hubs.append(dict(h=int(h),n=int(c),label=f"{cty[0]}, {cty[1]}",lat=float(sub.lat.mean()),lon=float(sub.lon.mean())))
hmap={b['h']:i for i,b in enumerate(hubs)}
print('hubs',[(x['label'],x['n']) for x in hubs])
# --- distances
for df_,nm in ((R,'r'),):
    pass
dop=[];nop=[]
for _,r in R.iterrows():
    d=hav(r.lat,r.lon,O.lat.values,O.lon.values); i=int(d.argmin()); dop.append(float(d[i])); nop.append(O.n[i])
R['dop']=dop;R['nop']=nop
R['band']=pd.cut(R.dop,[-1,25,50,100,1e9],labels=False)
PR=pd.DataFrame(pr); PR=PR[PR.d!=''].reset_index(drop=True)
print('proposals dated',len(PR),PR.d.min(),PR.d.max())
dpr=[];pre=[];lag=[];pn=[];pla=[];plo=[]
for _,r in R.iterrows():
    d=hav(r.lat,r.lon,PR.lat.values,PR.lon.values); dpr.append(float(d.min()))
    m=(d<=25)&(PR.d.values<=r.d) if r.d else np.zeros(len(PR),bool)
    if m.any():
        idx=np.where(m)[0]; j=idx[d[idx].argmin()]
        pre.append(True); lag.append((pd.Timestamp(r.d)-pd.Timestamp(PR.d[j])).days); pn.append(PR.n[j]); pla.append(float(PR.lat[j])); plo.append(float(PR.lon[j]))
    else: pre.append(False);lag.append(None);pn.append('');pla.append(None);plo.append(None)
R['dpr']=dpr;R['pre']=pre;R['lag']=lag;R['pn']=pn;R['pla']=pla;R['plo']=plo
# --- proposal-first stat, null baseline
win=R[(R.d>='2024-07-01')]
share=win.pre.mean(); lagmed=float(np.nanmedian(win.lag.astype(float)))
prlat=PR.lat.values;prlon=PR.lon.values;prd=PR.d.values
tl=np.array([v['latitude'] for v in cities]);tn=np.array([v['longitude'] for v in cities])
dates=win.d.values; kinds=win.kind.values
cl=np.array([v['lat'] for v in C.values()]);cn=np.array([v['lon'] for v in C.values()])
def run(match_kind,reps=300):
    out=[]
    for rep in range(reps):
        hit=0
        for dt,kd in zip(dates,kinds):
            if match_kind and kd=='county': i=rng.integers(0,len(cl)); la,lo=cl[i],cn[i]
            else: i=rng.integers(0,len(cities)); la,lo=tl[i],tn[i]
            d=hav(la,lo,prlat,prlon); hit+=bool(((d<=25)&(prd<=dt)).any())
        out.append(hit/len(dates))
    return float(np.mean(out))
nullpre=run(True); nullpre_towns=run(False,150)
print('since mid-2024 n',len(win),'pre',share,'null kind-matched',nullpre,'null towns',nullpre_towns,'lag days',lagmed)
# --- quarters
def qk(d):
    if not d: return None
    return 'Before 2025' if d<'2025-01-01' else f"{d[:4]} Q{(int(d[5:7])-1)//3+1}"
R['q']=R.d.map(qk)
qs=['Before 2025']+[f"{y} Q{q}" for y in (2025,2026) for q in (1,2,3,4)]
quarters=[dict(q=q,b=[int(((R.q==q)&(R.band==b)).sum()) for b in range(4)]) for q in qs]
print([ (x['q'],sum(x['b'])) for x in quarters])
med=lambda s:float(np.median(s))
print('median dop before 2025',med(R[R.d<'2025-01-01'].dop),'2026',med(R[R.d>='2026-01-01'].dop))
# --- states
sts=sorted(ST_ABBR.values()); sts.remove('DC')
So=Counter(O.s); Sp=Counter(PR.s); Sr=Counter()
for _,r in pol.iterrows(): Sr[ST_ABBR[r.state]]+=1
S=pd.DataFrame([dict(s=s,op=So[s],pr=Sp[s],r=Sr[s]) for s in sts])
rho_op,p_op=spearmanr(S.op,S.r); rho_pr,p_pr=spearmanr(S.pr,S.r)
print('rho',rho_op,p_op,rho_pr,p_pr,'corr op-pr',np.corrcoef(np.log1p(S.op),np.log1p(S.pr))[0,1])
def nb(cols,data):
    X=sm.add_constant(np.column_stack([np.log2(1+data[c]) for c in cols]))
    best=None
    # estimate alpha by ML
    m=sm.NegativeBinomial(data.r,X).fit(disp=0,maxiter=200)
    ci=m.conf_int()
    out=dict(alpha=float(m.params.iloc[-1]),pr2=float(m.prsquared),coef=[],n=len(data))
    for i,c in enumerate(['const']+cols):
        out['coef'].append(dict(k=c,b=float(m.params.iloc[i]),e=float(np.exp(m.params.iloc[i])),lo=float(np.exp(ci.iloc[i,0])),hi=float(np.exp(ci.iloc[i,1])),p=float(m.pvalues.iloc[i])))
    return out
models={'op':nb(['op'],S),'pr':nb(['pr'],S),'both':nb(['op','pr'],S)}
S2=S[~S.s.isin(['VA','TX'])]
models['both_noVATX']=nb(['op','pr'],S2)
for k,v in models.items(): print(k,round(v['alpha'],2),round(v['pr2'],3),[(c['k'],round(c['e'],2),round(c['lo'],2),round(c['hi'],2),round(c['p'],4)) for c in v['coef'][1:]])
# without OLS-type checks omitted
top=pd.concat([S.assign(x=1)]).sort_values('r',ascending=False).head(10)
print(top.to_string())
print('no operating states',[s for s in sts if So[s]==0])
# --- output
def clean_none(x): return None if x is None or (isinstance(x,float) and math.isnan(x)) else x
rest=[dict(loc=r['loc'],st=r.st,t=r.t,d=r.d,lat=round(r.lat,4),lon=round(r.lon,4),dop=round(r.dop,1),nop=r.nop,band=int(r.band),dpr=round(r.dpr,1),pre=bool(r.pre),
   lag=clean_none(r.lag),pn=r.pn,pla=clean_none(r.pla),plo=clean_none(r.plo),kind=r.kind) for _,r in R.iterrows()]
out=dict(rest=rest,
 op=[dict(n=o['n'],c=o['c'],s=o['s'],lat=o['lat'],lon=o['lon'],h=hmap.get(int(h),-1)) for o,h in zip(op,O.h)],
 hubs=hubs,quarters=quarters,
 pr=[dict(n=p['n'],s=p['s'],status=p['status'],d=p['d'],lat=p['lat'],lon=p['lon']) for p in PR.to_dict('records')],
 states=S.to_dict('records'),models=models,
 stats=dict(pre=share,nullpre=nullpre,nullpre_towns=nullpre_towns,lag=lagmed,rho_op=float(rho_op),rho_pr=float(rho_pr),p_op=float(p_op),p_pr=float(p_pr),nwin=int(len(win)),
   med_pre25=med(R[R.d<'2025-01-01'].dop),med_26=med(R[R.d>='2026-01-01'].dop),n_towns=int((R.kind=='town').sum()),n_places=int(len(R)),
   outliers=int(((R.dop>=100)&(R.dpr>=50)).sum()),n_policies=int(len(pol)),nonoperating_states=[s for s in sts if So[s]==0],ncities=len(cities)))
json.dump(out,open('atlas/backlash2.json','w'),separators=(',',':'))
print(out['stats'])
