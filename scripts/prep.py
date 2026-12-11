import json,re,math,pandas as pd,numpy as np
import geonamescache as g
d=json.load(open('county_cent.json'));C=d['c'];S=d['s']
name2st={v:k for k,v in S.items()}
ABBR={'AL':'Alabama','AK':'Alaska','AZ':'Arizona','AR':'Arkansas','CA':'California','CO':'Colorado','CT':'Connecticut','DE':'Delaware','DC':'District of Columbia','FL':'Florida','GA':'Georgia','HI':'Hawaii','ID':'Idaho','IL':'Illinois','IN':'Indiana','IA':'Iowa','KS':'Kansas','KY':'Kentucky','LA':'Louisiana','ME':'Maine','MD':'Maryland','MA':'Massachusetts','MI':'Michigan','MN':'Minnesota','MS':'Mississippi','MO':'Missouri','MT':'Montana','NE':'Nebraska','NV':'Nevada','NH':'New Hampshire','NJ':'New Jersey','NM':'New Mexico','NY':'New York','NC':'North Carolina','ND':'North Dakota','OH':'Ohio','OK':'Oklahoma','OR':'Oregon','PA':'Pennsylvania','RI':'Rhode Island','SC':'South Carolina','SD':'South Dakota','TN':'Tennessee','TX':'Texas','UT':'Utah','VT':'Vermont','VA':'Virginia','WA':'Washington','WV':'West Virginia','WI':'Wisconsin','WY':'Wyoming'}
# ---------- facilities
f=pd.read_csv('/mnt/user-data/uploads/5fc08a7c-Data_Centers_Database_-_FracTracker_Data_Centers.csv',dtype=str)
f['state']=f.state.str.strip(); f['location_confidence']=f.location_confidence.str.strip().str.capitalize()
f['sizerank']=f.sizerank.str.replace('Mega Campus','Mega campus')
def mwnum(v):
    try:
        x=float(str(v).replace(',',''))
        return None if x!=x else x
    except: return None
def rec(r):
    pb='Yes' if str(r.community_pushback).strip().lower()=='yes' else 'No'
    cg=[]
    for k,lab in [('community_group_website_1','Community group'),('community_group_website_2','Community group'),('petition_url','Petition')]:
        v=r.get(k)
        if isinstance(v,str) and v.startswith('http'): cg.append([lab,v])
    src=[r[k] for k in ['info_source_%d'%i for i in range(1,9)] if isinstance(r[k],str) and r[k].startswith('http')]
    o=lambda k:(r[k] if isinstance(r[k],str) else '')
    return dict(n=o('facility_name'),a=o('address'),c=o('city'),s=r.state,co=o('county'),lat=float(r.lat),lon=float(r.long),
      lc=o('location_confidence') or 'Low',sz=o('sizerank') or 'Unknown',op=o('operator_name'),t=o('tenant'),p=o('purpose'),
      mw=mwnum(r.mw),mwr=o('mw'),pw=o('power_source'),cl=o('cooling_source'),ct=o('cooling_type'),sq=o('facility_size_sqft'),ac=o('property_size_acres'),
      pb=pb,rs=o('resistance_status') if o('resistance_status') not in('Unknown',) else '',adv=o('advocacy_information'),cg=cg,src=src,up=o('date_updated'),
      d=(lambda s:f"{s[6:10]}-{s[0:2]}-{s[3:5]}" if re.match(r'\d\d/\d\d/\d{4}',s) else '')(o('date_created')),status=r.status)
f=f.dropna(subset=['lat','long'])
op=[rec(r) for _,r in f[f.status=='Operating'].iterrows()]
PIPE=['Proposed','Approved/Permitted/Under construction','Suspended','Expanding','Cancelled','Pre-proposal']
pr=[rec(r) for _,r in f[f.status.isin(PIPE)].iterrows()]
print(len(op),len(pr))
json.dump(op,open('atlas/facilities.json','w'),separators=(',',':'))
# ---------- policies
p=pd.read_csv('/mnt/user-data/uploads/75ce9413-policies.csv',dtype=str)
p=p[(p.level_of_government=='Local')&p.status.isin(['Passed','Signed/Enacted'])].copy().fillna('')
STFIX={'Lousiana':'Louisiana'}
bycs={}
for fp,v in C.items(): bycs.setdefault(fp[:2],{}).setdefault(v['name'].lower(),[]).append(fp)
FIX={('baltimore city','Maryland'):['24510'],('athens-clarke county','Georgia'):['13059'],('augusta-richmond county','Georgia'):['13245'],('new orleans','Louisiana'):['22071'],
     ('dubeque county','Iowa'):None,('nicolett county','Minnesota'):None,('winsdor county','Vermont'):None}
SPELL={'dubeque':'dubuque','nicolett':'nicollet','winsdor':'windsor'}
corr=[]
def counties(loc,state):
    st=STFIX.get(state,state); sf=name2st[st]
    key=(loc.lower(),st)
    if key in FIX and FIX[key]: return FIX[key],st
    toks=[t.strip() for t in loc.split(',')]
    sufre=r'\s+(County|Counties|Parish|Parishes|Borough|Census Area)$'
    def norm(t):
        t=re.sub(sufre,'',t,flags=re.I).strip().lower(); return SPELL.get(t,t)
    explicit=[norm(t) for t in toks if re.search(sufre,t,flags=re.I)]
    if toks and re.search(r'Counties$',toks[-1]): explicit=[norm(t) for t in toks[1:]]
    cand=explicit or [norm(t) for t in toks[1:]] or [norm(toks[0])]
    out=[]
    for c in cand:
        out+= [x for x in bycs[sf].get(c,[])]
    if not out: out=bycs[sf].get(norm(toks[0]),[])
    return list(dict.fromkeys(out)),st
rows=[]; unmapped=[]
for _,r in p.iterrows():
    state=r.state; loc=r.locality
    if loc=='Laurens County' and state=='Alabama': state='South Carolina'; corr.append('Laurens')
    fips,st=counties(loc,state)
    mech=(r.key_mechanism or '').lower(); nm=(r['name'] or '').lower()
    typ='Ban' if ('ban' in mech or 'prohibit' in nm) else 'Moratorium' if 'moratorium' in mech or 'moratorium' in nm else 'Zoning & siting rules'
    desc=(r.description or '')
    rows.append(dict(locality=loc,state=st,type=typ,date=r.last_action_date or '',end=r.end_date_moratorium,
        name=r['name'] or '',desc=desc[:400],url=(r.source_info if r.source_info.startswith('http') else ''),
        status=r.status,fips=fips,mech=r.key_mechanism or ''))
    if not fips: unmapped.append((loc,st))
pol=pd.DataFrame(rows)
print(len(pol),pol.type.value_counts().to_dict(),'unmapped',unmapped,'laurens',corr)
print('multi-county',(pol.fips.str.len()>1).sum(), 'counties',len({x for l in pol.fips for x in l}))
json.dump(pol.to_dict('records'),open('atlas/policies.json','w'),separators=(',',':'))
pol.to_pickle('pol.pkl'); json.dump(pr,open('pr.json','w')); json.dump(op,open('op.json','w'))
