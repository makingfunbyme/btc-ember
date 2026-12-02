"""Low turnover BTC trend strategy with volatility-aware entries and stops."""
from collections import deque
import math


class Indicators:
    def __init__(self):
        self.closes=[]; self.e8=self.e21=None; self.prev=None
        self.up=deque(maxlen=14); self.down=deque(maxlen=14); self.ret=deque(maxlen=30); self.tr=deque(maxlen=14)
    def push(self,b):
        c,h,l=int(b['c']),int(b['h']),int(b['l'])
        if self.prev is not None:
            d=c-self.prev; self.up.append(max(0,d)); self.down.append(max(0,-d))
            self.ret.append((c-self.prev)/self.prev); self.tr.append(max(h-l,abs(h-self.prev),abs(l-self.prev)))
        self.closes.append(c)
        if self.e8 is None and len(self.closes)>=8:self.e8=sum(self.closes[-8:])/8
        elif self.e8 is not None:self.e8+=2/9*(c-self.e8)
        if self.e21 is None and len(self.closes)>=21:self.e21=sum(self.closes[-21:])/21
        elif self.e21 is not None:self.e21+=2/22*(c-self.e21)
        rsi=None
        if len(self.up)==14:
            a,b=sum(self.up)/14,sum(self.down)/14; rsi=100 if b==0 else 100-100/(1+a/b)
        sigma=None
        if len(self.ret)==30:
            m=sum(self.ret)/30; sigma=math.sqrt(sum((x-m)**2 for x in self.ret)/30)
        atr=sum(self.tr)/len(self.tr) if self.tr else 0
        self.prev=c
        return c,self.e8,self.e21,rsi,sigma,atr


class Strategy:
    """First oversold setup, split entry, and regime-aware exits."""
    STOP=0.012
    def __init__(self):self.ind=Indicators();self.entry_seq=None;self.high=None;self.entered=False;self.add_at=None;self.sold_one=False;self.sold_two=False;self.sold_three=False;self.trailing_fired=False;self.sold_profit=False
    def on_batch(self,state,batch):
        bar=next((x for x in batch['bars'] if x['symbol']=='CBBTC'),None)
        if bar is None:return []
        c,e8,e21,rsi,sigma,atr=self.ind.push(bar)
        z=((c-e21)/(c*sigma)) if e21 is not None and sigma is not None and sigma>0 else None
        if state.warming_up:return []
        seq=batch['seq']; held=state.positions.get('CBBTC')
        if held:
            if self.add_at==seq and state.cash>=475_000_000:
                self.add_at=None
                return [{'side':'buy','symbol':'CBBTC','notional_quote_units':475_000_000,'max_slippage_bps':300}]
            self.high=max(self.high or c,c)
            val=state.value('CBBTC',held.qty); avg=c*held.cost/max(1,val)
            highvol=sigma is not None and sigma>=0.0018
            trend=highvol and e8 is not None and e21 is not None and e8>e21
            trail=self.high-2*atr if trend and atr else avg*(1-self.STOP)
            if c<=avg*(1-self.STOP):
                self.entry_seq=None;self.high=None
                return [{'side':'sell','symbol':'CBBTC','qty':held.qty,'max_slippage_bps':300}]
            if not trend and not self.sold_profit and held.qty>1 and (
                c>=avg*1.015 or (e8 is not None and c>=e8 and c>=avg*1.003)
            ):
                self.sold_profit=True
                return [{'side':'sell','symbol':'CBBTC','qty':held.qty//2,'max_slippage_bps':300}]
            if trend and c<=trail:
                if not self.trailing_fired and held.qty>1:
                    self.trailing_fired=True
                    return [{'side':'sell','symbol':'CBBTC','qty':held.qty//2,'max_slippage_bps':300}]
                self.entry_seq=None;self.high=None
                return [{'side':'sell','symbol':'CBBTC','qty':held.qty,'max_slippage_bps':300}]
            if seq>=1380 and not self.sold_three:
                self.sold_three=True
                return [{'side':'sell','symbol':'CBBTC','qty':held.qty//2,'max_slippage_bps':300}]
            if seq>=1320 and not self.sold_two:
                self.sold_two=True
                return [{'side':'sell','symbol':'CBBTC','qty':held.qty//2,'max_slippage_bps':300}]
            if seq>=1200 and not self.sold_one:
                self.sold_one=True
                return [{'side':'sell','symbol':'CBBTC','qty':held.qty//2,'max_slippage_bps':300}]
            return []
        if not self.entered and z is not None and z<=-2 and rsi is not None and rsi<30:
            spend=475_000_000
            if state.cash>=spend:
                self.entered=True;self.entry_seq=seq;self.add_at=seq+1;self.high=c
                return [{'side':'buy','symbol':'CBBTC','notional_quote_units':spend,'max_slippage_bps':300}]
        return []


strategy=Strategy()
