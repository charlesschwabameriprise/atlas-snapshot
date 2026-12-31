import json, os, urllib.request, urllib.parse
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Safari/605.1.15"
def ambil(u): return urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA,"Origin":"null"}),timeout=20).read().decode("utf8","replace")
os.makedirs("contoh",exist_ok=True)
S=""".SPX .NDX .DJI .IXIC .RUT .VIX .SOX .N225 .HSI .SSEC .KS11 .TWII .NSEI .AXJO .STI .GDAXI .FTSE .FCHI .STOXX50E .BVSP .JKSE .DXY .VVIX .VIX9D .VIX3M .KLSE .FTMIB .IBEX .AEX .SSMI .MXX .GSPTSE .MOVE .VIX6M .VIX1Y .OVX .GVZ .VXN .SKEW
EUR= GBP= JPY= CHF= AUD= NZD= CAD= CNY= SGD= IDR= SEK= NOK= KRW= INR= MYR= THB= PHP= HKD= TWD= VND= BRL= MXN= ZAR= TRY= PLN= XAU= XAG= EURJPY= EURGBP=
@GC.1 @SI.1 @PL.1 @PA.1 @CL.1 @LCO.1 @NG.1 @HG.1 @C.1 @W.1 @S.1 @KC.1 @SB.1 @CC.1 @CT.1 @SP.1 @ND.1 @DJ.1 @TFS.1 @US.1 @TY.1
US1M US2M US3M US6M US1Y US2Y US3Y US5Y US7Y US10Y US20Y US30Y DE10Y-DE GB10Y-GB JP10Y-JP FR10Y-FR IT10Y-IT ES10Y-ES CA10Y-CA AU10Y-AU CN10Y-CN KR10Y-KR IN10Y-IN ID10Y-ID BR10Y-BR""".split()
sp=[r[0].replace("-",".") for r in json.load(open("dat/pasar.json"))["rows"][:320]]
A=S+[x for x in sp]+"SPY QQQ IWM DIA GLD SLV USO TLT IEF LQD HYG SMH EEM FXI EWJ EIDO XLK XLF XLE XLV XLI XLY XLP XLU XLB XLRE XLC IBIT VXX".split(); out={}
for i in range(0,len(A),120):
    u="https://quote.cnbc.com/quote-html-webservice/restQuote/symbolType/symbol?symbols="+urllib.parse.quote("|".join(A[i:i+120]),safe="")+"&requestMethod=itv&noform=1&partnerId=2&fund=1&exthrs=1&output=json"
    for q in json.loads(ambil(u))["FormattedQuoteResult"]["FormattedQuote"]: out[q["symbol"]]=q
json.dump(out,open("contoh/kutip.json","w"),separators=(",",":")); print("HASIL",len(out),[k for k,v in out.items() if not v.get("last")])
for s in ["NVDA","AAPL",".SPX",".NDX",".DJI",".RUT","EUR=","JPY=","@GC.1","@CL.1","US10Y",".JKSE",".N225",".HSI",".GDAXI",".FTSE"]:
    open("contoh/menit_"+s.replace("@","_").replace("=","").replace(".","")+".json","w").write(ambil("https://ts-api.cnbc.com/harmony/app/charts/1D.json?symbol="+urllib.parse.quote(s,safe="")))
open("contoh/rss.xml","w").write(ambil("https://www.cnbc.com/id/100003114/device/rss/rss.html"))
