"""Compare uploaded OPW daily means with model history; run in input directory."""
import json, pathlib, hashlib
import numpy as np
import pandas as pd
P=pathlib.Path(__file__).resolve().parent
base=json.loads((P/'history-summary-observed-audit.json').read_text())
configs=[('Athlone','Athlone',26027,'Athlone corrected data.json','local'),('Carrick-on-Shannon','Jamestown',26085,'Carrick-On-Shannon data.json','nearby downstream proxy'),('Carrick-on-Shannon','Carrick',26324,'Carrick-On-Shannon data.json','local'),('Athlone','Athlone-Weir',26333,'Athlone corrected data.json','local alternative')]
results=[]; inventory=[]; paired=[]
for town,station,id,model_file,relationship in configs:
    f=P/(station+'-OPW.json'); raw=json.loads(f.read_text()); s=next(x for x in raw if x['ts_shortname']=='WEB.Day.Mean')
    assert s['ts_unitsymbol']=='cumec' and int(s['rows'])==len(s['data'])
    d=pd.DataFrame(s['data'],columns=['date','observed_m3s','quality_code']); d['date']=d.date.astype(str).str[:10]; assert not d.date.duplicated().any(); d=d.set_index('date')
    m=json.loads((P/model_file).read_text())['daily']; model=pd.Series(m['river_discharge'],index=m['time'],name='modelled_m3s'); assert len(model)==3653 and model.index.is_unique
    d=model.to_frame().join(d); d['observed_m3s']=pd.to_numeric(d.observed_m3s,errors='coerce'); d['quality_code']=pd.to_numeric(d.quality_code,errors='coerce')
    valid=d[np.isfinite(d.observed_m3s)&(d.observed_m3s>=0)&(d.quality_code!=-1)].copy()
    inv=dict(town=town,station=station,station_id=id,relationship=relationship,source_url=f'https://waterlevel.ie/hydro-data/data/internet/stations/0/{id}/Q/year.json',source_file=f.name,sha256=hashlib.sha256(f.read_bytes()).hexdigest(),archive_rows=len(s['data']),archive_numeric=sum(r[1] is not None for r in s['data']),paired_days=len(valid),missing_baseline_days=3653-len(valid),quality_codes={str(int(k)):int(v) for k,v in valid.quality_code.value_counts().items()},yearly_paired_days={str(k):int(v) for k,v in valid.groupby(valid.index.str[:4]).size().items()})
    inventory.append(inv)
    if valid.empty: continue
    valid['town']=town;valid['station_id']=id;valid['retained_screened']=valid.quality_code.isin([31,36]);paired.append(valid.rename_axis('date').reset_index())
    for label,x in [('all_numeric',valid),('codes_31_36_only',valid[valid.retained_screened])]:
        p=x.modelled_m3s;o=x.observed_m3s
        row=dict(town=town,station=station,station_id=id,relationship=relationship,filter=label,n=len(x),coverage_pct=len(x)/3653*100,first_date=x.index.min(),last_date=x.index.max(),correlation=p.corr(o),model_mean=p.mean(),observed_mean=o.mean(),mean_difference_pct=100*(p.sum()/o.sum()-1),mae=abs(p-o).mean(),rmse=np.sqrt(((p-o)**2).mean()),nse=1-((p-o)**2).sum()/((o-o.mean())**2).sum(),model_min=p.min(),observed_min=o.min(),model_max=p.max(),observed_max=o.max(),model_peak_date=p.idxmax(),observed_peak_date=o.idxmax())
        for q in [.5,.95,.99]:
            row[f'model_p{int(q*100)}']=p.quantile(q);row[f'observed_p{int(q*100)}']=o.quantile(q)
        hi=o>=o.quantile(.99); hp=p>=p.quantile(.99);row['observed_top_days']=int(hi.sum());row['coincident_top_days']=int((hi&hp).sum());results.append(row)
base['opw_shannon_audit']={'source':'Office of Public Works National Hydrometric Archive','source_documentation':'https://data.gov.ie/dataset/hydrodata-discharge-complete-as-daily-data','period':'2016-01-01 to 2025-12-31','method':'Pairwise complete UTC calendar dates; daily means only; no infilling; quality sensitivity using codes 31 and 36 only. This screen does not imply error-free observations.','limitations':['Athlone local comparison supports river identification but has substantial magnitude underestimation.','Carrick local discharge archive response empty; Jamestown proxy is sparse and has no numeric daily mean below 53 m³/s. Its bias is not local model bias.','No independent prospective forecast skill test. Thresholds and winter events remain model-derived and unchanged.'],'inventory':inventory,'results':results}
base['data_categories']={'modelled_historical_discharge':'Open-Meteo/GloFAS historical simulation; P95/P99 and winter event counts','observed_historical_discharge':'Gauge-derived OPW and IHRN discharge for independent validation; not threshold input','live_forecast_discharge':'Open-Meteo three-day prediction; retrieve at question time; not observed discharge'}
(P/'history-summary-opw-audit.json').write_text(json.dumps(base,indent=2,ensure_ascii=False,allow_nan=False))
pd.DataFrame(results).to_csv(P/'river-watch-opw-validation.csv',index=False)
pd.concat(paired,ignore_index=True).to_csv(P/'river-watch-opw-paired-daily.csv',index=False)
print([(r['station'],r['filter'],r['n']) for r in results]); print('Outputs verified')
