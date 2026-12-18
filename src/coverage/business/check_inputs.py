"""Inventory frozen inputs, cache public CIK-to-industry reference and prevent accidental local execution."""
import os,json,hashlib,gzip,csv,sys
from pathlib import Path
assert os.environ.get('SLURM_JOB_ID') and __debug__
import pandas as pd, numpy as np
from snapshots import read,HERE,Sections
from statements import digest
import requests
P=Path('coverage/business')
CACHE=P/'cache'
CACHE.mkdir(exist_ok=True,parents=True)
ASSETS=Path('web-product/dist/data')
def loadref():
    header={'User-Agent':'Azalea academic reproducibility check','Accept':'application/vnd.github+json'}
    base="https://raw.githubusercontent.com/datasets/s-and-p-500-companies/"
    info={}
    for tag in ['2024','2025','2026','latest']:
        if (CACHE/('industry-'+tag+'.json')).exists():
            print('reference available',tag);continue
        try:
            if tag=='latest':
                url=base+'main/data/constituents.csv'
            else:
                req=requests.get("https://api.github.com/repos/datasets/s-and-p-500-companies/commits",
                  params={'path':'data/constituents.csv','until':tag+'-03-31T23:59:59Z','per_page':1},headers=header,timeout=(6,16))
                req.raise_for_status()
                ref=req.json()[0]
                sha=ref['sha'];print('version',tag,ref['commit']['committer']['date'],sha)
                url=base+sha+"/data/constituents.csv"
            resp=requests.get(url,headers={'User-Agent':header['User-Agent']},timeout=(6,20));resp.raise_for_status()
            data=resp.content;rows=list(csv.DictReader(data.decode('utf-8-sig').splitlines()))
            print('industry file',tag,len(rows),list(rows[0]))
            assert 490<=len(rows)<530
            assert 'CIK' in rows[0] and 'GICS Sub-Industry' in rows[0] and 'GICS Sector' in rows[0]
            assert len({int(row['CIK']) for row in rows})>470
            path=CACHE/('industry-'+tag+'.csv');path.write_bytes(data)
            (CACHE/('industry-'+tag+'.json')).write_text(json.dumps(dict(url=url,rows=len(rows),digest=digest(path))))
        except Exception as exc:print('external reference',tag,str(exc)[:200])
if __name__=='__main__':
    print('started',os.environ['SLURM_JOB_ID'],os.getenv('SLURM_CPUS_PER_TASK'),os.getenv('SLURM_MEM_PER_NODE'))
    print('modules',sys.version.split()[0])
    print('cache',HERE,ASSETS,list(sorted(p.name for p in ASSETS.glob('*')))[:12])
    print('files',list(sorted(p.name for p in (ASSETS/'2025').glob('*')))[:12])
    for x in (2024,2025,2026):
        frame=read(x);print('input',x,len(frame),list(frame.columns)[:25])
        if x==2025:
            print('cols',list(frame.columns))
            print('market',pd.read_parquet('market/panel_2025.parquet').columns.tolist()[:24]) if Path('market/panel_2025.parquet').is_file() else print('market panel absent')
        print('frozen',x, [(n,(HERE/'repr'/f'{x}_{n}.npy').exists()) for n in ['business','phrases','risk','mda']],(HERE/'dense'/f'business_{x}.npz').exists())
    with Sections('business') as arc:
        for x in (2025,2026):
            for r in read(x).loc[lambda df:df.cik.isin([320187,1065280,1018724])].itertuples():
                t=arc.read(r.acc)
                print(x,r.cik,r.acc,len(t),t.lower().count('footwear'),t.lower().count('cybersecurity'),t[:100].replace('\n',' '))
    from peers import choose_doc,readfile,path
    obj=json.loads(Path('coverage/extended.json').read_text())
    for k in ['320187','1065280','1018724']:
        print('attrs',k,list(obj[k])[:16]);f=choose_doc(obj[k])
        if not f:continue
        t=readfile(path(f))['text']
        print('current',k,f['date'],f['acc'],len(t),t.lower().count('footwear'),t.lower().count('cybersecurity'),t[:134])
    loadref()
    print('ready')
