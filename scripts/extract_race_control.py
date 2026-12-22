"""Extract deduplicated race-control messages from Timing71 replay archive."""
import csv, datetime as dt, json, zipfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
messages={}
with zipfile.ZipFile(root/'data/timing71_le_mans_2025.zip') as z:
    for name in z.namelist():
        if not name.endswith('.json'): continue
        obj=json.loads(z.read(name))
        for msg in obj.get('messages',[]):
            if len(msg)>=4 and msg[3]=='raceControl':
                messages[(msg[0],msg[2])]=msg
with (root/'data/lemans_2025_race_control_replay.csv').open('w',encoding='utf-8',newline='') as f:
    writer=csv.writer(f); writer.writerow(['timestamp_utc','timestamp_local_summer','unix_ms','message'])
    for (stamp,text),_ in sorted(messages.items()):
        t=dt.datetime.fromtimestamp(stamp/1000,dt.timezone.utc)
        writer.writerow([t.isoformat(),(t+dt.timedelta(hours=2)).isoformat().replace('+00:00','+02:00'),int(stamp),text])
print('unique messages:',len(messages))
