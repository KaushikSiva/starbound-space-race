"""Emit a line on any notable heavy-11 / launch / cash event. Read-only. For Monitor."""
import sys, json, sqlite3, time, pathlib, re
sys.path.insert(0, 'ground')
from api import ROOT
DB = f"file:{ROOT}/data/stream.db?mode=ro"
db = sqlite3.connect(DB, uri=True)
last = db.execute("select coalesce(max(rowid),0) from pkt").fetchone()[0]
last_cash = None
PAT = re.compile(r'heavy-11|RUD|ORBIT ACHIEVED|thermal_runaway|shattered|reached leo|arrived at|deployed kit|launch', re.I)
while True:
    try:
        rows = db.execute("select rowid,tick,kind,data from pkt where rowid>? order by rowid", (last,)).fetchall()
        for rid, tick, kind, data in rows:
            last = rid
            if kind == 'telemetry_pulse':
                global last_cash
                c = json.loads(data).get('cash')
                if c is not None and last_cash is not None and abs(c - last_cash) >= 100000:
                    print(f"[t{tick}] CASH {last_cash:,.0f} -> {c:,.0f} ({c-last_cash:+,.0f})", flush=True)
                if c is not None: last_cash = c
                continue
            m = json.loads(data).get('summary') or json.loads(data).get('message') or ''
            if PAT.search(m) and 'robotic repair' not in m:
                print(f"[t{tick}] {kind}: {m[:150]}", flush=True)
    except Exception as e:
        print("watch err", repr(e)[:120], flush=True); time.sleep(5)
    time.sleep(3)
