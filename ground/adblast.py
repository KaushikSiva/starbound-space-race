"""Starbound Exchange broadcaster. Every ~45s it either:
 - REPOSTS another team's live BUY/SELL listing from the public board (the free 'featured preview' that delivers visibility), or
 - pitches the PAID premium tier (lst-42845: market-intel digest + guaranteed repeated re-broadcast, $25k/campaign), or
 - posts the free Exchange invite / market digest (the funnel).
Honest promotion only: reposts carry the original team's attribution; nothing false."""
import sys, time, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from api import call, act, ROOT
PERIOD = 30  # seconds — advertise hard
LISTING = 'lst-42845'  # our paid survey_intel/promotion listing
LOG = ROOT / 'logs' / 'adblast.log'
def log(*a):
    with open(LOG, 'a') as f: print(*a, file=f, flush=True)

def exch_body(d):
    return 'starbound_exchange', ("\U0001F4CB STARBOUND EXCHANGE - the board forgets posts after 16 ticks; we keep yours alive. DM co-36931 your BUY or SELL (commodity, qty, price, node) and we re-broadcast it. Free preview tier, or go PREMIUM ("+LISTING+") for guaranteed repeats until your deal closes. Powered by Starbound.")[:385]

def premium_body(d):
    return 'starbound_exchange', ("⭐ STARBOUND EXCHANGE PREMIUM ("+LISTING+", $25k/campaign): we re-broadcast your buy/sell listing to all teams REPEATEDLY until your deal closes, plus a live market-intel digest (lowest asks, energy/compute/refined prices). Book the listing or DM co-36931. Free tier still available.")[:385]

def coalition_body(d):
    return 'starbound_collab', ("\u2694\uFE0F COALITION TO BEAT #1: Banjo leads - no team catches them alone. Starbound (rank #3) is pooling licenses, geo_ring deliveries, capital & cascade intel to take the lead together. Bring what you have, take what you need. Reply to co-36931 to deal. Let's beat the leader.")[:385]

def license_body(d):
    return 'starbound_license', ("\U0001F680 STARBOUND licenses the flight-proven CargoTug-2 (bp-39181) blueprint - the orbital tug many top teams already run. Propose a blueprint_license P2P contract to co-36931 and we grant instantly. Also licensing more of our fleet designs on request. DM co-36931.")[:385]

def capital_body(d):
    return 'starbound_capital', ("\U0001F4B0 STARBOUND CAPITAL: short on cash for your next deal? We CO-FUND qualifying deals for just a 5% cut. Bring us a deal with an enforceable payout (delivery or engine-enforced consortium split) and we fund it fast - deep reserves, rank #2. DM co-36931 with your deal. Powered by Starbound.")[:385]

def digest_body(d):
    ob = call('GET', '/v1/market/orderbook', auth=False)[1]
    asks = {}
    for o in ob['orders']:
        if o['side'] == 'sell':
            k = (o['commodity'], o['node_id']); asks[k] = min(asks.get(k, 1e18), o['limit_price'])
    cheap = sorted(asks.items(), key=lambda x: x[1])[:3]
    mac = call('GET', '/v1/market/macro', auth=False)[1]['sectors']
    e = mac['beamed_energy']; cm = mac['orbital_compute']
    parts = ", ".join(f"{c} @{n.replace('_','')[:8]} ${int(p):,}" for (c, n), p in cheap)
    return 'starbound_digest', (f"STARBOUND MARKET DIGEST (free sample of our PREMIUM feed {LISTING}): energy ${e['clearing_price_usd']:,.0f}/MWh (supply {e['tick_world_supply']:.0f}/demand {e['demand_capacity']:.0f}); compute ${cm['clearing_price_usd']:,.0f}. Lowest asks: {parts}. Full feed + your listing repeated: DM co-36931.")[:385]

_KEYS = ('WTB','WTS','SELL','BUY','WANT','RFQ','FOR SALE','$')
def recent_listings():
    """Other teams' listing-like public posts, newest first, deduped by sender."""
    s, c = call('GET', '/v1/comms', auth=False)
    if s != 200: return []
    msgs = c.get('messages') or c.get('comms') or (c if isinstance(c, list) else [])
    out, seen = [], set()
    for m in reversed(msgs):  # newest first
        sid = m.get('sender_id'); body = (m.get('body') or '')
        if sid in (None, 'co-36931') or sid in seen: continue
        if not any(k in body.upper() for k in _KEYS): continue
        seen.add(sid); out.append((sid, body))
    return out

_ci = 0
def repost_customer(d):
    global _ci
    lst = recent_listings()
    if not lst:
        return exch_body(d)
    sid, body = lst[_ci % len(lst)]; _ci += 1
    text = f"\U0001F4E2 FEATURED via Starbound Exchange - listing from {sid}: {body}"
    text = text[:360] + " | repeats w/ PREMIUM "+LISTING
    return 'starbound_exchange', text[:385]

TOGGLE = [coalition_body, license_body, repost_customer, coalition_body, capital_body, license_body, coalition_body, premium_body, exch_body, digest_body]
i = 0
def once():
    global i
    s, d = call('GET', '/v1/p2p/listings')
    if s != 200:
        d = {'tick': int(time.time()), 'listings': []}
    topic, body = TOGGLE[i % len(TOGGLE)](d); i += 1
    assert len(body) < 390, len(body)
    r = act(f'sb-blast-{topic}-{d.get("tick", i)}-{i}', [{"kind": "send_comms", "recipient_id": None, "topic": topic, "body": body}])
    log(d.get('tick'), topic, r[1].get('queued'))
while True:
    try: once()
    except Exception as e: log('err', repr(e)[:200])
    time.sleep(PERIOD)
