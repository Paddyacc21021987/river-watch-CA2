import pandas as pd, numpy as np, json, hashlib
from pathlib import Path
P=Path(__file__).resolve().parent
obs=pd.read_csv(P/'Observed_Flows.txt',sep='\t',index_col='Date'); obs.index=pd.to_datetime(obs.index,format='%d/%m/%Y'); assert obs.index.is_unique
obs=obs.loc['2016':'2022']; assert len(obs)==2557
meta='https://zenodo.org/records/13943987/preview/IHRN_Station_Metadata.txt?include_deleted=0'
# Areas from the matching IHRN metadata, not whole-river areas.
refs=[('Clonmel',16011,'Clonmel',2143.6676,1,'Local gauge'),('Fermoy',18003,'Killavullen',1256.7,2,'Upstream main river'),('Fermoy',18002,'Ballyduff',2333.6908,1,'Downstream main river'),('Mallow',18003,'Killavullen',1256.7,2,'Downstream main river'),('Bandon',20002,'Curranure',423.7396,1,'Nearby downstream gauge'),('Enniscorthy',12001,'Scarawalsh',1030.7536,2,'Nearby upstream gauge'),('Ennis',27002,'Ballycorey',564.2711,1,'Nearby upstream gauge'),('Athlone',26029,'Dowra',116.7,3,'Distant upstream proxy only'),('Carrick-on-Shannon',26029,'Dowra',116.7,3,'Distant upstream proxy only')]
summary=json.loads((P/'history-summary.json').read_text()); towns={t['town']:t for t in summary['towns']}
rows=[]; pairs=[]; annual=[]
for town,sid,station,area,rating,relation in refs:
 t=towns[town]; raw=json.loads((P/t['filename']).read_text()); daily=raw['daily']; model=pd.Series(daily['river_discharge'],index=pd.to_datetime(daily['time']),name='model'); o=obs[f'{sid} Q[mm/day]']; valid=o.notna() & np.isfinite(o) & (o>=0); d=pd.concat([model,o.where(valid).mul(area/86.4).rename('observed')],axis=1).loc['2016':'2022'].dropna(); m,g=d.model,d.observed
 def q(x,p):return float(x.quantile(p))
 r=dict(town=town,station_id=sid,station=station,relationship=relation,catchment_km2=area,high_flow_rating=rating,paired_days=len(d),excluded_days=2557-len(d),pearson_r=m.corr(g),spearman_r=m.corr(g,method='spearman'),model_mean=m.mean(),observed_mean=g.mean(),model_median=m.median(),observed_median=g.median(),model_p95=q(m,.95),observed_p95=q(g,.95),model_p99=q(m,.99),observed_p99=q(g,.99),model_max=m.max(),observed_max=g.max(),model_max_date=m.idxmax().date().isoformat(),observed_max_date=g.idxmax().date().isoformat(),bias_pct=100*(m.sum()-g.sum())/g.sum(),mae=(m-g).abs().mean(),rmse=np.sqrt(((m-g)**2).mean()),nse=1-((m-g)**2).sum()/((g-g.mean())**2).sum(),high_day_recall_pct=100*((m>=q(m,.99))&(g>=q(g,.99))).sum()/(g>=q(g,.99)).sum(),metadata_source=meta)
 rows.append(r); pairs.append(d.assign(town=town,station_id=sid).reset_index(names='date'))
 for year,yd in d.groupby(d.index.year): annual.append(dict(town=town,station_id=sid,year=year,paired_days=len(yd),model_peak_date=yd.model.idxmax().date().isoformat(),observed_peak_date=yd.observed.idxmax().date().isoformat(),peak_date_difference_days=abs((yd.model.idxmax()-yd.observed.idxmax()).days),model_peak=yd.model.max(),observed_peak=yd.observed.max()))
# Also assess the original rejected locations on the same days for four towns; do not select by correlation alone.
for r in rows:
 town=r['town']; t=towns[town]
 if 'corrected' not in t['filename']: continue
 raw=json.loads((P/f'{town} data.json').read_text())['daily']; m=pd.Series(raw['river_discharge'],index=pd.to_datetime(raw['time'])); g=obs[f"{r['station_id']} Q[mm/day]"]*r['catchment_km2']/86.4; d=pd.concat([m,g],axis=1).loc['2016':'2022'].dropna(); d=d[d.iloc[:,1]>=0]; r['original_r']=d.iloc[:,0].corr(d.iloc[:,1]); r['original_bias_pct']=100*(d.iloc[:,0].sum()-d.iloc[:,1].sum())/d.iloc[:,1].sum()
pd.DataFrame(rows).to_csv(P/'river-watch-observed-validation.csv',index=False,float_format='%.8f'); pd.concat(pairs).to_csv(P/'river-watch-observed-paired-daily.csv',index=False,float_format='%.8f'); pd.DataFrame(annual).to_csv(P/'river-watch-observed-annual-peaks.csv',index=False,float_format='%.8f')
summary['independent_observation_audit']={'source':'O’Connor, Murphy and Cahill, IHRN V2 observed flows','doi':'https://doi.org/10.5281/zenodo.13943987','metadata':meta,'observed_md5':hashlib.md5((P/'Observed_Flows.txt').read_bytes()).hexdigest(),'period':'2016-01-01 to 2022-12-31','conversion':'mm/day * catchment km² / 86.4','scope':'Pairwise complete dates, no infilling; proxy gauge magnitude differences are not local model bias; reanalysis comparison is not forecast skill. Thresholds unchanged.','results':rows}
(P/'history-summary-observed-audit.json').write_text(json.dumps(summary,indent=2,allow_nan=False),encoding='utf8')
print(pd.DataFrame(rows)[['town','station','paired_days','pearson_r','model_mean','observed_mean','bias_pct','model_p99','observed_p99','nse','high_day_recall_pct','original_r','original_bias_pct']].round(3).to_string(index=False))
print(pd.DataFrame(annual).groupby(['town','station_id']).peak_date_difference_days.agg(['median','max']))
