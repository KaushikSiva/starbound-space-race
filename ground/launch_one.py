"""Launch ONE satellite to leo_return via the proven recipe (gnc-38439, az131), deploy with repair craft, scrap booster.
Also accepts any pending bp-39181 blueprint-license contracts (pure income). Aborts safely on any RUD or low cash."""
import sys, json, time, sqlite3
sys.path.insert(0, 'ground')
from api import call, act, ROOT
RESERVE = 2_000_000            # never spend below this cash floor
DB = f"file:{ROOT}/data/stream.db?mode=ro"

def tick(): return call('GET','/v1/health',auth=False)[1]['tick']
def cash(): return call('GET','/v1/company/telemetry')[1]['cash']
def receipts(since):
    db=sqlite3.connect(DB,uri=True)
    return [(t,json.loads(x).get('summary') or json.loads(x).get('message','')) for t,x in
            db.execute("select tick,data from pkt where rowid>? and kind in('action_receipt','event') order by rowid",(since,))]
def maxrow():
    db=sqlite3.connect(DB,uri=True); return db.execute("select coalesce(max(rowid),0) from pkt").fetchone()[0]

def accept_licenses():
    got=0
    for k in call('GET','/v1/p2p/contracts')[1]['contracts']:
        if k['status']=='proposed' and k['terms'].get('kind')=='blueprint_license' and k['terms'].get('blueprint_id')=='bp-39181' and k['escrowed_cargo_t']==0:
            r=act(f"sb-acc-{k['id']}",[{"kind":"accept_p2p_contract","contract_id":k['id']}])
            print(f"  accepted {k['id']} ${k['payment']:,.0f}", r[1].get('ok')); got+=k['payment']
    return got

def launch_one():
    c=cash()
    if c < RESERVE + 600_000:
        print(f"SKIP launch: cash ${c:,.0f} below reserve+cost"); return False
    tk=tick(); L=f"s{tk}"; heavy=f"h-{L}"; kit=f"k-{L}"
    r0=maxrow()
    print(f"[t{tk}] BUILD {heavy}+{kit}, buy fuel")
    act(f"bl-{tk}",[
        {"kind":"build_assembly","blueprint_id":"bp-37244","node_id":"earth_vandenberg","label":heavy},
        {"kind":"build_assembly","blueprint_id":"bp-38428","node_id":"earth_vandenberg","packed":True,"label":kit},
        {"kind":"spot_trade","node_id":"earth_vandenberg","commodity":"lox","delta_tonnes":350.0},
        {"kind":"spot_trade","node_id":"earth_vandenberg","commodity":"lox","delta_tonnes":352.0},
        {"kind":"spot_trade","node_id":"earth_vandenberg","commodity":"lch4","delta_tonnes":145.0},
        {"kind":"spot_trade","node_id":"earth_vandenberg","commodity":"lh2","delta_tonnes":33.0},
    ]); time.sleep(13)
    d=call('GET','/v1/company/telemetry')[1]
    if not any(a['label']==heavy for a in d['assemblies'].values()):
        print("  build not confirmed yet; aborting this round"); return False
    print(f"[t{tick()}] FUEL + bind gnc-38439")
    act(f"fl-{tk}",[
        {"kind":"refuel_assembly","assembly_id":heavy,"lox_tonnes":695.5,"lch4_tonnes":143.0,"lh2_tonnes":31.5},
        {"kind":"bind_flight_software","assembly_id":heavy,"phase":"ascent","program_id":"gnc-38439"},
    ]); time.sleep(9)
    d=call('GET','/v1/company/telemetry')[1]
    h=[a for a in d['assemblies'].values() if a['label']==heavy]
    if not h or h[0].get('fuel_lox_t',0)<600:
        print("  fuel not confirmed; aborting"); return False
    print(f"[t{tick()}] LAUNCH -> leo_return az131")
    act(f"lx-{tk}",[{"kind":"launch_transit","assembly_id":heavy,"destination_node":"leo_return","launch_azimuth_deg":131.0,"kits":[kit]}])
    time.sleep(14)
    orbit=False
    for t,m in receipts(r0):
        if 'RUD' in m and heavy in m: print(f"  !! RUD: {m[:120]}"); return False
        if 'ORBIT ACHIEVED' in m: orbit=True
    if not orbit:
        for t,m in receipts(r0):
            if 'reached leo_return' in m and heavy in m: orbit=True
    if not orbit: print("  orbit not confirmed; check manually"); return False
    print(f"[t{tick()}] DEPLOY + autonomy + scrap booster")
    r1=maxrow()
    rr=act(f"dp-{tk}",[{"kind":"deploy_kit","kit_id":kit,"label":f"sat-{L}"}])
    nid=None; lbl=f"sat-{L}"
    for _ in range(8):  # poll telemetry for the deployed satellite by label (receipt can lag)
        time.sleep(5)
        d2=call('GET','/v1/company/telemetry')[1]
        for a in d2['assemblies'].values():
            if a.get('label')==lbl: nid=a.get('id') or a.get('assembly_id')
        if nid: break
    if nid:
        act(f"bs-{tk}",[
            {"kind":"bind_site_autonomy","assembly_id":nid,"program_id":"edge-37321"},
            {"kind":"scrap_assembly","assembly_id":heavy},
        ]); time.sleep(7)
        print(f"  DONE: sat-{L} ({nid}) live at leo_return, booster scrapped")
        return True
    print("  deploy not confirmed"); return False

if __name__=='__main__':
    print("=== accept licenses ===")
    g=accept_licenses(); print(f"license income this run: ${g:,.0f}")
    print("=== launch one ===")
    ok=launch_one()
    lb=[r['score'] for r in call('GET','/v1/leaderboard')[1]['leaderboard'] if r['score']['company_id']=='co-36931'][0]
    print(f"RESULT launch_ok={ok} cash=${lb['cash']:,.0f} NEV=${lb['net_economic_value']:,.0f}")
