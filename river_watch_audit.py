"""Reproduce River Watch's internal history audit (Python standard library only).
Run in a folder containing history-summary.json and the original/corrected JSONs.
This checks the uploaded model data, not observed gauge accuracy.
"""
import csv, json, hashlib, datetime, math, statistics
from decimal import Decimal
from pathlib import Path
root=Path(__file__).resolve().parent
summary=json.loads((root/'history-summary.json').read_text())
dates=[(datetime.date(2016,1,1)+datetime.timedelta(days=i)).isoformat() for i in range(3653)]
winters=[f'{y}/{str(y+1)[-2:]}' for y in range(2016,2025)]
rows=[]; series={}
for town in summary['towns']:
    name=town['town']; path=root/town['filename']; d=json.loads(path.read_text(),parse_float=Decimal)
    t=d['daily']['time']; x=[Decimal(v) for v in d['daily']['river_discharge']]
    assert t==dates and len(x)==len(t) and all(v.is_finite() and v>=0 for v in x)
    assert d['daily_units']['river_discharge']=='m³/s'
    assert hashlib.sha256(path.read_bytes()).hexdigest()==town['source_sha256']
    assert abs(float(d['latitude'])-town['grid_latitude'])<1e-6 and abs(float(d['longitude'])-town['grid_longitude'])<1e-6
    ordered=sorted(x)
    def percentile(p):
        position=Decimal(len(x)-1)*Decimal(p); i=int(position)
        return ordered[i]+(position-i)*(ordered[i+1]-ordered[i])
    p95,p99=percentile('.95'),percentile('.99')
    assert abs(float(p95)-town['p95'])<1e-9 and abs(float(p99)-town['p99'])<1e-9
    counts=[]
    for year in range(2016,2025):
        previous=False; count=0
        for day,flow in zip(t,x):
            if f'{year}-10-01'<=day<=f'{year+1}-03-31':
                high=flow>=p99; count+=int(high and not previous); previous=high
        counts.append(count)
    assert counts==[town['winter_events'][w] for w in winters]
    assert sum(counts)==town['total_events'] and sum(counts[:4])==town['first_four'] and sum(counts[-4:])==town['last_four']
    trial='Not applicable'
    if 'corrected' in path.name:
        trial_file=next(root.glob(f'{name} check*.json'))
        candidates=json.loads(trial_file.read_text(),parse_float=Decimal)
        match=[c for c in candidates if c['latitude']==d['latitude'] and c['longitude']==d['longitude']]
        assert len(candidates)==9 and len(match)==1
        assert match[0]['daily']['time']==t[-365:] and match[0]['daily']['river_discharge']==x[-365:]
        trial='365/365 match'
    rows.append(dict(town=name,river=town['river'],file=path.name,records=len(x),missing_dates=0,duplicate_dates=0,invalid_flows=0,units='m3/s',requested_lat=town['request_latitude'],requested_lon=town['request_longitude'],grid_lat=d['latitude'],grid_lon=d['longitude'],minimum=min(x),mean=statistics.mean(x),median=statistics.median(x),p95=p95,p99=p99,p99_sorted_lower=ordered[3615],p99_sorted_upper=ordered[3616],maximum=max(x),maximum_date=t[x.index(max(x))],**{f'events_{w}':n for w,n in zip(winters,counts)},total_events=sum(counts),first_four=sum(counts[:4]),last_four=sum(counts[-4:]),summary_match='PASS',sha256_match='PASS',trial_check=trial,forecast_url=town['forecast_url'],history_url=town['history_url'],observed_gauge_comparison='NOT COMPLETED',river_grid_identity='PROVISIONAL'))
    series[name]=x
with (root/'river-watch-data-audit.csv').open('w',newline='',encoding='utf-8-sig') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
with (root/'river-watch-daily-history.csv').open('w',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f); w.writerow(['date',*series]);w.writerows([day,*[x[i] for x in series.values()]] for i,day in enumerate(dates))
for up,down in [('Mallow','Fermoy'),('Carrick-on-Shannon','Athlone')]:
    a,b=series[up],series[down]; print(up,down,'correlation',statistics.correlation(list(map(float,a)),list(map(float,b))),'downstream >= upstream days',sum(y>=x for x,y in zip(a,b)))
print('All internal checks passed. Observed gauge and GIS validation remain outstanding.')
