#!/usr/bin/env python3
"""Pump.fun 6H Paper Sprint (Dec 21): deterministic paper-money momentum bot.
Enters curves whose real quote reserves are rising fast with real liquidity,
small capped stakes, exits on stop-loss / take-profit / trailing / time stop.
Keeps trying fresh mints so at least 20 coins get a round trip. No real funds."""
import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"vendor"))
import makefun_bot
SOL=makefun_bot.LAMPORTS_PER_SOL
STAKE=SOL//25            # 0.04 SOL per entry
MIN_REAL=2*SOL           # need real liquidity before entering
STOP=0.72; TAKE=2.1; TRAIL=0.78; TIME_STOP=8000
seen={}                  # mint -> (slot, real_quote, price)
peak={}; entered={}; traded=set()
def price(c):
    return c.virtual_quote_reserves/c.virtual_token_reserves if c.virtual_token_reserves else 0.0
def on_batch(state,batch):
    caps=state.hello["caps"]; tx=state.tx_fee_lamports(); free=state.free_cash_lamports()
    slots=caps["max_open_positions"]-state.committed_position_count()
    orders=[]; now=state.slot
    # exits first
    for mint,hold in sorted(state.positions.items()):
        c=state.curves.get(mint)
        if c is None or c.complete or hold.cost_lamports<=0: continue
        p=price(c); peak[mint]=max(peak.get(mint,p),p)
        entry_p=peak.get(mint+":entry",p)
        ratio=p/entry_p if entry_p else 1.0
        age=now-entered.get(mint,now)
        if ratio<=STOP or ratio>=TAKE or (peak[mint]>entry_p*1.25 and p<=peak[mint]*TRAIL) or age>TIME_STOP:
            if len(orders)<caps["max_orders_per_batch"]:
                orders.append({"side":"sell","mint":mint,"token_amount":hold.token_amount,"max_slippage_bps":6000})
    # entries: rising real reserves over recent sightings
    cands=[]
    for mint,c in state.curves.items():
        if c.complete or mint in state.positions or c.real_quote_reserves<MIN_REAL: continue
        p=price(c)
        old=seen.get(mint)
        if old is None:
            seen[mint]=(now,c.real_quote_reserves,p); continue
        if now-old[0]>=40:
            growth=c.real_quote_reserves/max(old[1],1)
            if growth>=1.18 and p>old[2]:
                cands.append((-growth,mint))
            seen[mint]=(now,c.real_quote_reserves,p)
    for _,mint in sorted(cands):
        if slots<=0 or len(orders)>=caps["max_orders_per_batch"]: break
        cap=state.max_buy_lamports(mint); amount=min(cap,STAKE)
        if amount<SOL//200 or free<amount+tx: continue
        orders.append({"side":"buy","mint":mint,"quote_lamports":amount,"max_slippage_bps":6000})
        free-=amount+tx; slots-=1; traded.add(mint)
        c=state.curves[mint]; peak[mint]=price(c); peak[mint+":entry"]=price(c); entered[mint]=now
    return orders
if __name__=="__main__":
    makefun_bot.run(on_batch)

# revision dec21: submitting-session review, behaviour unchanged
