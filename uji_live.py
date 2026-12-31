import json, re, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor as T
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Safari/605.1.15"
def ambil(u,t=15):
    r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA,"Origin":"null","Accept":"*/*"}),timeout=t); return r,r.read()
def cn(l):
    u="https://quote.cnbc.com/quote-html-webservice/restQuote/symbolType/symbol?symbols="+urllib.parse.quote("|".join(l),safe="")+"&requestMethod=itv&noform=1&partnerId=2&fund=1&exthrs=1&output=json"
    q=json.loads(ambil(u)[1])["FormattedQuoteResult"]["FormattedQuote"]; return q if isinstance(q,list) else [q]
S=""".SPX .NDX .DJI .IXIC .RUT .VIX .SOX .N225 .HSI .CSI300 .SSEC .KS11 .TWII .NSEI .AXJO .STI .GDAXI .FTSE .FCHI .STOXX50E .STOXX .BVSP .JKSE .DXY .VVIX .VIX9D .VIX3M .SKEW .KLSE .SETI .PSI .SENSEX .FTMIB .IBEX .AEX .SSMI .MXX .GSPTSE .TRAN .MOVE
EUR= GBP= JPY= CHF= AUD= NZD= CAD= CNY= SGD= IDR= SEK= NOK= KRW= INR= MYR= THB= PHP= HKD= TWD= VND= BRL= MXN= ZAR= TRY= PLN= XAU= XAG= BTC= ETH= BTC.CM= ETH.CM= EURJPY= EURGBP=
@GC.1 @SI.1 @PL.1 @PA.1 @CL.1 @LCO.1 @NG.1 @HG.1 @C.1 @W.1 @S.1 @KC.1 @SB.1 @CC.1 @CT.1 @HO.1 @RB.1 @LC.1 @LH.1 @SP.1 @ND.1 @DJ.1 @TFS.1 @RTY.1 @US.1 @TY.1 @VX.1
US1M US2M US3M US6M US1Y US2Y US3Y US5Y US7Y US10Y US20Y US30Y DE10Y-DE GB10Y-GB JP10Y-JP FR10Y-FR IT10Y-IT ES10Y-ES CA10Y-CA AU10Y-AU CN10Y-CN KR10Y-KR IN10Y-IN ID10Y-ID BR10Y-BR DE2Y-DE GB2Y-GB JP2Y-JP
BRK.B BBCA-ID BBRI-ID BBCA.JK BBCA.ID SPY GLD TLT IBIT TSM LLY 7203.T-JP 7203-JP 700-HK 005930-KR ASML-NL""".split()
def ringk(q): return f"{q.get('symbol')}={q.get('last')}/{q.get('change_pct')}/{q.get('previous_day_closing')}/{q.get('last_timedate')}/{q.get('realTime')}/{q.get('code')}"
for i in range(0,len(S),45):
    try: print("HASIL Q"," ; ".join(ringk(q) for q in cn(S[i:i+45])))
    except Exception as e: print("HASIL Q",repr(e)[:200])
try: print("HASIL NVDA",json.dumps({k:v for k,v in cn(["NVDA"])[0].items()})[:3000]); print("HASIL FX",json.dumps(cn(["EUR="])[0])[:900]); print("HASIL 10Y",json.dumps(cn(["US10Y"])[0])[:900])
except Exception as e: print("HASIL",repr(e))
sp=[r[0].replace("-",".") for r in json.load(open("dat/pasar.json"))["rows"][:220]]
for k in (100,200):
    try: q=cn(sp[:k]); print("HASIL batch",k,len(q),sum(1 for z in q if z.get("last")))
    except Exception as e: print("HASIL batch",k,repr(e)[:120])
def ch(a):
    s,r=a
    try:
        x,b=ambil(f"https://ts-api.cnbc.com/harmony/app/charts/{r}.json?symbol={urllib.parse.quote(s,safe='')}"); p=json.loads(b)["barData"].get("priceBars") or []; return f"HASIL chart {s} {r} n={len(p)} acao={x.headers.get('Access-Control-Allow-Origin')} {p[0]['tradeTime'] if p else ''}..{p[-1]['tradeTime'] if p else ''} close={p[-1]['close'] if p else ''}"
    except Exception as e: return f"HASIL chart {s} {r} {repr(e)[:90]}"
for z in T(8).map(ch,[(s,r) for s in ("NVDA",".SPX","EUR=","@GC.1","US10Y",".JKSE","BBCA-ID","BTC.CM=") for r in ("1D","5D")]+[("NVDA",r) for r in ("1M","3M","6M","1Y","5Y","ALL","YTD")]): print(z)
src=open("atlas_perusahaan.py").read(); W=re.findall(r'\("([A-Z0-9]+)", "([^"]+)", "([A-Z]+)", "(https?://[^"]+)"\)',src)
def rs(w):
    try: x,b=ambil(w[3],12); return f"HASIL rss {w[0]} {w[2]} acao={x.headers.get('Access-Control-Allow-Origin')} n={b.count(b'<item')+b.count(b'<entry')} {w[3]}"
    except Exception as e: return f"HASIL rss {w[0]} {repr(e)[:60]}"
for z in T(16).map(rs,W): print(z)
