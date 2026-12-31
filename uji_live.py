import json, urllib.request, asyncio
from concurrent.futures import ThreadPoolExecutor as T
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Safari/605.1.15"
U={
"cnbc":"https://quote.cnbc.com/quote-html-webservice/restQuote/symbolType/symbol?symbols=AAPL%7CNVDA%7C.SPX%7C.IXIC%7C%40GC.1%7C%40CL.1%7CUS10Y%7CEUR%3D%7C.JKSE%7C.VIX&requestMethod=itv&noform=1&partnerId=2&fund=1&exthrs=1&output=json&events=1",
"cnbc_chart":"https://ts-api.cnbc.com/harmony/app/charts/1D.json?symbol=NVDA",
"cnbc_rss":"https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114",
"yahoo_chart":"https://query1.finance.yahoo.com/v8/finance/chart/NVDA?interval=1m&range=1d",
"nasdaq":"https://api.nasdaq.com/api/quote/NVDA/info?assetclass=stocks",
"goldapi":"https://api.gold-api.com/price/XAU",
"swissquote":"https://forex-data-feed.swissquote.com/public-quotes/bboquotes/instrument/XAU/USD",
"fng":"https://api.alternative.me/fng/?limit=30",
"coinbase":"https://api.exchange.coinbase.com/products/BTC-USD/ticker",
"kraken":"https://api.kraken.com/0/public/Ticker?pair=XBTUSD,EURUSD,GBPUSD,USDJPY",
"okx":"https://www.okx.com/api/v5/market/ticker?instId=XAUT-USDT",
"raw":"https://raw.githubusercontent.com/charlesschwabameriprise/atlas-snapshot/main/atlas_snapshot.json",
"erapi":"https://open.er-api.com/v6/latest/USD",
"stooq":"https://stooq.com/q/l/?s=nvda.us&f=sd2t2ohlcv&h&e=csv",
}
def g(kv):
    n,u=kv
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA,"Origin":"null","Accept":"*/*"}),timeout=20)
        b=r.read(200000).decode("utf8","replace"); return n,r.status,"ACAO=",r.headers.get("Access-Control-Allow-Origin"),"CC=",r.headers.get("Cache-Control"),b[:1500 if n in("cnbc","fng","cnbc_chart") else 260].replace("\n"," ")
    except Exception as e: return n,repr(e)[:160]
for x in T(8).map(g,U.items()): print("HASIL",*x)
def hl(b):
    r=urllib.request.urlopen(urllib.request.Request("https://api.hyperliquid.xyz/info",data=json.dumps(b).encode(),headers={"Content-Type":"application/json","Origin":"null"}),timeout=20)
    return r.headers.get("Access-Control-Allow-Origin"),json.loads(r.read())
try:
    a,d=hl({"type":"perpDexs"}); print("HASIL hl",a,[x and x["name"] for x in d])
    for n in [x["name"] for x in d if x]:
        try: print("HASIL hl",n,str(hl({"type":"allMids","dex":n})[1])[:1800])
        except Exception as e: print("HASIL hl",n,repr(e)[:80])
except Exception as e: print("HASIL hl",repr(e))
async def ws(n,u,sub):
    import websockets
    try:
        async with websockets.connect(u,origin="null",open_timeout=15) as w:
            if sub: await w.send(json.dumps(sub))
            for i in range(3): print("HASIL ws",n,str(await asyncio.wait_for(w.recv(),12))[:260])
    except Exception as e: print("HASIL ws",n,repr(e)[:160])
async def m():
    await asyncio.gather(ws("hl","wss://api.hyperliquid.xyz/ws",{"method":"subscribe","subscription":{"type":"allMids","dex":"xyz"}}),ws("binance","wss://data-stream.binance.vision/ws/btcusdt@miniTicker",None),ws("kraken","wss://ws.kraken.com/v2",{"method":"subscribe","params":{"channel":"ticker","symbol":["EUR/USD","USD/JPY"]}}),ws("coinbase","wss://ws-feed.exchange.coinbase.com",{"type":"subscribe","product_ids":["BTC-USD"],"channels":["ticker"]}))
asyncio.run(m())
