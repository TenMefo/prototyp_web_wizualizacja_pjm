"""Build an independent, re-runnable correction library from the source library."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from hashlib import sha256
import csv
import json
import os
import statistics
from rotation_correction import VERSION, correct_clip

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'dane'/'biblioteka'
ACTIVE=BASE/'korekta-obrotow-v3'

def write_json(path,value):
    temp=path.with_suffix('.tmp')
    with temp.open('w',encoding='utf8') as f:
        json.dump(value,f,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    temp.replace(path)

def process(entry):
    original=json.loads((BASE/(entry['id']+'.json')).read_text())
    clip=correct_clip(original)
    write_json(ACTIVE/(entry['id']+'.json'),clip)
    audit=clip['rotationCorrection']
    result={**entry,'duration':round(clip['frames'][-1]['t'],4),'rotationCorrection':audit}
    return result,len(clip['frames'])

def main():
    ACTIVE.mkdir(exist_ok=True)
    raw=(BASE/'index.json').read_bytes()
    index=json.loads(raw)
    items=[];frames=0
    with ProcessPoolExecutor(max_workers=min(4,os.cpu_count() or 1)) as pool:
        for i,(item,count) in enumerate(pool.map(process,index['clips'],chunksize=10),1):
            items.append(item);frames+=count
            if i%100==0 or i==len(index['clips']):print(f'{i}/{len(index["clips"])}',flush=True)
    audits=[item['rotationCorrection'] for item in items]
    report={'version':VERSION,'sourceIndexSha256':sha256(raw).hexdigest(),'clips':len(items),'keyframes':frames,'syntheticInbetweens':sum(x['syntheticInbetweens'] for x in audits),'needsVisualReview':sum(x['needsVisualReview'] for x in audits),'changedClips':sum(x['changedHandFrames']>0 or x['addedSeconds']>.001 or x['armPoleFrames'] or x['fingerSpikeFrames'] for x in audits),'changedHandFrames':sum(x['changedHandFrames'] for x in audits),'addedSecondsMedian':round(statistics.median(x['addedSeconds'] for x in audits),4),'addedSecondsMax':max(x['addedSeconds'] for x in audits)}
    for stage in ('before','after'):
        allmetrics=[a[stage] for a in audits]
        report[stage]={k:max(x[k] for x in allmetrics) for k in ('wristBend','wristSpeed','armSpeed','headSpeed','fingerSpeed')}
        report[stage].update({k:sum(x[k] for x in allmetrics) for k in ('bendOutliers','speedOutliers')})
        report[stage].update(clipsOver85=sum(x['wristBend']>85 for x in allmetrics),clipsOver600=sum(x['wristSpeed']>600 for x in allmetrics))
    write_json(ROOT/'dane'/'raport-obrotow.json',report)
    with (ROOT/'dane'/'raport-obrotow.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f,delimiter=';')
        w.writerow(['id','gest','zgięcie przed','zgięcie po','prędkość przed','prędkość po','korekta dłoni (klatki)','znaczna korekta pomiaru (klatki)','dodatkowe sekundy','do przeglądu'])
        for entry,a in zip(items,audits):
            w.writerow([entry['id'],entry['word'],a['before']['wristBend'],a['after']['wristBend'],a['before']['wristSpeed'],a['after']['wristSpeed'],a['changedHandFrames'],a['largeMeasuredCorrections'],a['addedSeconds'],a['needsVisualReview']])
    # Publish the independent index only when every clip has been processed.
    write_json(ACTIVE/'index.json',{**index,'processing':VERSION,'sourceIndexSha256':report['sourceIndexSha256'],'rotationAudit':report,'clips':items})
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)

if __name__=='__main__':main()
