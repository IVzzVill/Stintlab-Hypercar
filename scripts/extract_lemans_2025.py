"""Extrae y valida las vueltas del Ferrari 83 del informe oficial FIA WEC 2025.
Requiere pdfplumber; no clasifica neutralizaciones por duración de vuelta.
"""
import argparse
import csv
import re
from pathlib import Path
import pdfplumber

PATTERN = re.compile(r'(?<![\d:.])(\d{1,3})\s+([123])\s+(\d+:\d{2}\.\d{3})(B?)\s+(\d+(?::\d{2})?\.\d{3})\s+(\d+:\d{2}\.\d{3})\s+(\d+:\d{2}\.\d{3})\s+(\d+\.\d)\s+((?:\d+:)?\d+:\d{2}\.\d{3})')
RANGES = {145:(1,4),146:(5,110),147:(111,216),148:(217,322),149:(323,387)}

def seconds(value):
    fields = value.split(':')
    return sum(float(v)*60**i for i,v in enumerate(reversed(fields)))

def extract(path):
    entries={}
    with pdfplumber.open(path) as pdf:
        for page, (lo, hi) in RANGES.items():
            text=pdf.pages[page].extract_text() or ''
            for m in PATTERN.finditer(text):
                lap, driver, lap_time, pit, s1, s2, s3, speed, elapsed = m.groups()
                lap=int(lap)
                if not lo <= lap <= hi: continue
                if lap in entries: raise ValueError(f'duplicate lap {lap}')
                entries[lap]={'lap':lap,'driver':int(driver),'lap_time_s':seconds(lap_time),'sector1_s':seconds(s1),'sector2_s':seconds(s2),'sector3_s':seconds(s3),'speed_kph':float(speed),'elapsed_s':seconds(elapsed),'pit_crossing':bool(pit),'pdf_page':page+1}
    if sorted(entries) != list(range(1,388)): raise ValueError(f'missing laps: {sorted(set(range(1,388))-entries.keys())}')
    rows=list(entries.values()); rows.sort(key=lambda r:r['lap'])
    previous=0
    for r in rows:
        if abs(r['elapsed_s']-previous-r['lap_time_s']) > .002: raise ValueError(f"elapsed mismatch lap {r['lap']}")
        if abs(r['sector1_s']+r['sector2_s']+r['sector3_s']-r['lap_time_s']) > .003: raise ValueError(f"sector mismatch lap {r['lap']}")
        previous=r['elapsed_s']
    if abs(previous-86573.332)>.001: raise ValueError(f'final time mismatch {previous}')
    return rows

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('pdf'); parser.add_argument('output'); args=parser.parse_args()
    rows=extract(args.pdf)
    with Path(args.output).open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0].keys()); writer.writeheader(); writer.writerows(rows)
    print(f"{len(rows)} laps; {sum(r['pit_crossing'] for r in rows)} pit-lane marks; final {rows[-1]['elapsed_s']:.3f}s")
if __name__=='__main__': main()
