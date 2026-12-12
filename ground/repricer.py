"""Lower the price of unsold Starbound listings step by step, never below a profitable floor.
Never buys, accepts contracts or broadcasts. Prints a line only for things a person should see."""
import json, sys, time, pathlib, sqlite3
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from api import call, act, ROOT
ME, CUT, EVERY = 'co-36931', 0.90, 120      # 10% cut every 120 ticks (about 5 minutes) without a sale
LIVE = '--live' in sys.argv
LOG = ROOT / 'logs' / 'repricer.log'
HEAVY_COST, HEAVY_MIN_T = 491000, 20        # heavy-4 rocket + fuel, tick 1664
# key: marker that identifies our listing; floor: lowest price allowed; ref: program/blueprint sold
ITEMS = {
 'starter_ap': dict(mark='autopilot gnc-37333. 3 real', floor=3000, ref='gnc-37333', kind='software_license', node='earth', cap=20,
   desc='Starter Lifter Mk-I autopilot gnc-37333. 3 real flights, 3 orbits, all from Vandenberg. Our sim: 900/900, all 50 sites. Propose software_license P2P.'),
 'heavy_ap': dict(mark='autopilot gnc-37279', floor=5000, ref='gnc-37279', kind='software_license', node='earth', cap=20,
   desc='Heavy-A autopilot gnc-37279. 4 real flights, 4 orbits, up to 29.6t payload, from Vandenberg. Needs Heavy-A design bp-37244. Propose software_license P2P.'),
 'heavy_bp': dict(mark='rocket design bp-37244', floor=4000, ref='bp-37244', kind='software_license', node='earth', cap=20,
   desc='Heavy-A rocket design bp-37244: 650t methalox + 220t hydrolox, 4/4 flights, 29.6t flown to leo_freeflyer. Propose blueprint_license P2P.'),
 'repair_bp': dict(mark='RepairBot-R design bp-37770', floor=3000, ref='bp-37770', kind='software_license', node='earth', cap=20,
   desc='RepairBot-R design bp-37770: fabricator craft with radiator. Repaired our satellites in orbit; all later lost. Carry spare avionics. blueprint_license P2P.'),
 'sat_ctl': dict(mark='controller edge-37321', floor=2000, ref='edge-37321', kind='software_license', node='earth', cap=20,
   desc='Solar satellite controller edge-37321: debris dodging, coolant leak isolation, storm throttling. Does not stop debris wear. Propose software_license P2P.'),
 'custom_ap': dict(mark='Custom ascent autopilot', floor=6000, ref=None, kind='software_license', node='earth', cap=5,
   desc='Custom ascent autopilot for your rocket design, tuned in our simulator. DM co-36931 your stages, site and payload first. Test on the flight stand.'),
 'ads': dict(mark='Starbound Ads', floor=500, ref=None, kind='software_license', node='earth', cap=10,
   desc='Starbound Ads: your message broadcast 10 times, every 16 ticks, marked sponsored. ${p:,}. DM co-36931 your text first (max 300 characters).'),
 'pad': dict(mark='Vandenberg pad $', floor=300, ref=None, kind='launch_rideshare', node='earth_vandenberg', cap=4,
   desc='Vandenberg pad ${p:,}/launch + 150 Mbps dish $40/pass. Azimuth 115-205: direct to sso_polar (189.3) and leo_return (130.9), no plane change.'),
 'launch': dict(mark='Heavy-A launch to', floor=26000, ref=None, kind='launch_rideshare', node='earth_vandenberg', cap=29, dest='leo_freeflyer',
   desc='Heavy-A launch to leo_freeflyer, ${p:,}/t, 20t minimum. 4/4 flights reached orbit. DM co-36931 to agree terms before paying.'),
}
assert ITEMS['launch']['floor'] * HEAVY_MIN_T > HEAVY_COST * 1.05, 'launch floor would lose money'
assert all(i['floor'] > 0 for i in ITEMS.values())

def log(*a):
    with open(LOG, 'a') as f: print(*a, file=f)
def nxt(price, floor): return max(floor, int(round(price * CUT / 100.0) * 100))
def mine():
    s, d = call('GET', '/v1/p2p/listings')
    if s != 200: raise RuntimeError(f'listings {s}')
    out = {}
    for k, it in ITEMS.items():
        m = [l for l in d['listings'] if l['company_id'] == ME and it['mark'] in l['description']]
        if m: out[k] = m
    return d['tick'], out
def reprice(tick, sold):
    _, cur = mine(); acts = []; ch = []
    for k, ls in cur.items():
        it = ITEMS[k]; old = min(l['unit_price'] for l in ls); new = nxt(old, it['floor'])
        if k in sold or new >= old: continue
        assert new >= it['floor']
        desc = it['desc'].replace('${p:,}', f'${new:,}'); assert len(desc) <= 160
        acts += [{'kind': 'cancel_listing', 'listing_id': l['id']} for l in ls]
        if k == 'pad': acts.append({'kind': 'set_earth_pad_tariff', 'spaceport_id': 'earth_vandenberg', 'public_access': True, 'launch_fee_usd': float(new), 'dish_peering_fee_usd': 40.0})
        p = {'kind': 'publish_service_listing', 'service_kind': it['kind'], 'node_id': it['node'], 'unit_price': float(new), 'capacity': float(it['cap']), 'description': desc}
        if it.get('dest'): p['destination_node'] = it['dest']
        acts.append(p); ch.append(f'{k} {old:,.0f}->{new:,}')
    if not acts: log(tick, 'no change: all at floor or sold'); return
    log(tick, '; '.join(ch))
    if LIVE: log(tick, act(f'sb-reprice-{tick}', acts))
    else: print(tick, 'DRY RUN', '; '.join(ch))
def main():
    db = sqlite3.connect(f"file:{ROOT/'data'/'stream.db'}?mode=ro", uri=True)
    last_seq = db.execute("select coalesce(max(rowid),0) from pkt").fetchone()[0]
    seen = {}; sold = set(); last = None; errs = 0
    while True:
        try:
            s, c = call('GET', '/v1/p2p/contracts'); tick = c['tick']
            for x in c['contracts']:
                cid, st = x.get('id') or x.get('contract_id'), x.get('status')
                if seen.get(cid) != st:
                    seen[cid] = st; print('CONTRACT', json.dumps(x)[:600], flush=True)
                    ref = json.dumps(x)
                    sold |= {k for k, it in ITEMS.items() if it['ref'] and it['ref'] in ref}
            for rid, d in db.execute("select rowid,data from pkt where rowid>? and kind='dm_received' order by rowid", (last_seq,)):
                last_seq = rid; j = json.loads(d)
                if j['sender_id'] != ME: print('MESSAGE from', j['sender_id'], json.dumps(j)[:700], flush=True)
            if last is None and '--hold' in sys.argv: last = tick   # restart without an extra cut
            if last is None or tick - last >= EVERY: reprice(tick, sold); last = tick
            if not LIVE: return
            if tick >= 10070: print('Game ending, repricer stopped', flush=True); return
            errs = 0
        except Exception as e:
            errs += 1; log('error', repr(e)[:300])
            if errs in (20, 200): print('REPRICER having trouble:', repr(e)[:200], flush=True)
        time.sleep(8)
main()
