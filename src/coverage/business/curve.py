"""Daily *historical*, adjusted-close return paths and rolling volatility.
Both charts stop at the 2025 decision date and use only the already eligible panel.
"""
from corpus import *
from market_frame import read_data,residuals,symbol
import sys
M=Path('market')
def series():
    h,all_prices=read_data()
    y=2025
    panel=pd.read_parquet(M/'panel_2025.parquet')
    r=all_prices.loc[(all_prices.index>pd.Timestamp('2024-03-31'))&(all_prices.index<=pd.Timestamp('2025-03-31')),panel.id]
    assert r.index.max()<=pd.Timestamp('2025-03-31') and r.index.min()>pd.Timestamp('2024-03-31')
    raw,_=residuals(r)
    stock=load(CACHE/'stock.json.gz')
    assert set(map(int,stock))==set(panel.cik)
    assert np.allclose(np.exp(panel.total_252.to_numpy()),(r.tail(252).std()*np.sqrt(252)).to_numpy())
    assert np.allclose(raw.corr(min_periods=100).to_numpy(),np.load(M/'predictors_2025.npz')['resid'],atol=1e-6)
    # Do not fill the missing prices as if the return were zero.
    prices=pd.concat([pd.read_parquet(M/f'{yy}.parquet',columns=['date','cik','symbol','adjusted_close','volume']) for yy in (2024,2025)],ignore_index=True)
    prices['id']=prices.cik.astype(int).astype(str)+'.'+symbol(prices.symbol)
    prices['date']=pd.to_datetime(prices.date)
    prices=prices[prices.id.isin(panel.id)&prices.date.isin(r.index)].copy()
    prices.loc[(prices.volume<=0)|(prices.adjusted_close<=0),'adjusted_close']=np.nan
    values=prices.pivot(index='date',columns='id',values='adjusted_close').reindex(index=r.index,columns=panel.id)
    start=values.bfill().iloc[0,:]
    path=100*(values.div(start,axis=1)-1)
    assert np.isfinite(start).all() and path.count().min()>=180
    stock_list=load(CACHE/'stock.json.gz')
    for k,(v,a,b) in stock_list.items():
        company=panel[panel.cik==int(k)]
        assert len(company)==1
        assert abs(v-np.exp(float(company.total_252.iloc[0]))*100)<.006
    vol=100*r.rolling(21,min_periods=16).std()*np.sqrt(252)
    dates=r.index.strftime('%Y-%m-%d').tolist()
    pack=lambda x:[round(float(y),2) if np.isfinite(y) else None for y in x]
    series={int(z.cik):[pack(path.iloc[:,i]),pack(vol.iloc[:,i])] for i,z in enumerate(panel.itertuples())}
    assert len(series)==346
    save(CACHE/'curve.json.gz',dict(dates=dates,lines=series))
    print('PAST_ONLY',dates[0],dates[-1],len(dates),len(series))
if __name__=='__main__':series()
