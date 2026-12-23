import json
import os
import feedparser
import yfinance as yf
from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))

# Major Indian Indices
INDICES = {
    "NIFTY 50": {"symbol": "^NSEI", "exchange": "NSE"},
    "BSE SENSEX": {"symbol": "^BSESN", "exchange": "BSE"},
    "NIFTY BANK": {"symbol": "^NSEBANK", "exchange": "NSE"},
    "NIFTY IT": {"symbol": "^CNXIT", "exchange": "NSE"},
    "BSE MIDCAP": {"symbol": "^BSEMD", "exchange": "BSE"},
}

# Nifty 50 Basket (Used to compute REAL Top Gainers, Top Losers & Screener)
NIFTY_STOCKS = [
    ("RELIANCE.NS", "Reliance Industries", "Energy"),
    ("TCS.NS", "Tata Consultancy Services", "IT"),
    ("HDFCBANK.NS", "HDFC Bank", "Banking"),
    ("INFY.NS", "Infosys", "IT"),
    ("ICICIBANK.NS", "ICICI Bank", "Banking"),
    ("BHARTIARTL.NS", "Bharti Airtel", "Telecom"),
    ("SBIN.NS", "State Bank of India", "PSU Bank"),
    ("ITC.NS", "ITC Ltd", "FMCG"),
    ("LT.NS", "Larsen & Toubro", "Infra"),
    ("KOTAKBANK.NS", "Kotak Mahindra Bank", "Banking"),
    ("HINDUNILVR.NS", "Hindustan Unilever", "FMCG"),
    ("AXISBANK.NS", "Axis Bank", "Banking"),
    ("BAJFINANCE.NS", "Bajaj Finance", "NBFC"),
    ("MARUTI.NS", "Maruti Suzuki", "Auto"),
    ("SUNPHARMA.NS", "Sun Pharma", "Pharma"),
    ("TATAMOTORS.NS", "Tata Motors", "Auto"),
    ("M&M.NS", "Mahindra & Mahindra", "Auto"),
    ("HCLTECH.NS", "HCL Technologies", "IT"),
    ("NTPC.NS", "NTPC Ltd", "Power"),
    ("TATASTEEL.NS", "Tata Steel", "Metals"),
    ("ASIANPAINT.NS", "Asian Paints", "Consumer"),
    ("TITAN.NS", "Titan Company", "Consumer"),
    ("ADANIENT.NS", "Adani Enterprises", "Conglomerate"),
    ("INDUSINDBK.NS", "IndusInd Bank", "Banking"),
    ("ULTRACEMCO.NS", "UltraTech Cement", "Cement"),
    ("WIPRO.NS", "Wipro Ltd", "IT"),
    ("POWERGRID.NS", "Power Grid Corp", "Power"),
    ("COALINDIA.NS", "Coal India", "Mining"),
    ("BAJAJFINSV.NS", "Bajaj Finserv", "NBFC"),
    ("TECHM.NS", "Tech Mahindra", "IT"),
]

RSS_FEEDS = [
    "https://www.moneycontrol.com/rss/marketreports.xml",
    "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
]

# Indicative India landed multipliers (excl. 3% GST & making charges)
# Adjust slightly if you want closer alignment to IBJA (ibjarates.com) or retail jewellers
GOLD_INDIA_MULTIPLIER = 1.155
SILVER_INDIA_MULTIPLIER = 1.20

def get_indices():
    results = []
    for name, meta in INDICES.items():
        try:
            t = yf.Ticker(meta["symbol"])
            hist = t.history(period="5d")
            if len(hist) >= 2:
                curr = float(hist["Close"].iloc[-1])
                prev = float(hist["Close"].iloc[-2])
                diff = curr - prev
                pct = (diff / prev) * 100
                results.append({
                    "exchange": meta["exchange"],
                    "name": name,
                    "val": f"{curr:,.2f}",
                    "diff": f"{'▲' if diff >= 0 else '▼'} {diff:+.2f} ({pct:+.2f}%)",
                    "pct": f"{pct:+.2f}%",
                    "pos": diff >= 0
                })
        except Exception as e:
            print(f"Index error {name}: {e}")
    return results

def get_bullion():
    try:
        usd_inr = yf.Ticker("INR=X").history(period="2d")["Close"].iloc[-1]
        gold_hist = yf.Ticker("GC=F").history(period="5d")["Close"]
        silver_hist = yf.Ticker("SI=F").history(period="5d")["Close"]

        # 1 troy ounce = 31.1035 grams; adjusted with India import duty & landed estimate
        gold_24k_10g = (float(gold_hist.iloc[-1]) / 31.1035) * 10 * float(usd_inr) * GOLD_INDIA_MULTIPLIER
        gold_prev = (float(gold_hist.iloc[-2]) / 31.1035) * 10 * float(usd_inr) * GOLD_INDIA_MULTIPLIER
        gold_chg = gold_24k_10g - gold_prev
        gold_pct = (gold_chg / gold_prev) * 100

        silver_1kg = (float(silver_hist.iloc[-1]) / 31.1035) * 1000 * float(usd_inr) * SILVER_INDIA_MULTIPLIER
        silver_prev = (float(silver_hist.iloc[-2]) / 31.1035) * 1000 * float(usd_inr) * SILVER_INDIA_MULTIPLIER
        silver_chg = silver_1kg - silver_prev
        silver_pct = (silver_chg / silver_prev) * 100

        return {
            "gold24k": f"{round(gold_24k_10g):,}",
            "gold22k": f"{round(gold_24k_10g * 0.9167):,}",
            "goldChgStr": f"{'+' if gold_chg >= 0 else '-'}₹{abs(round(gold_chg))} ({gold_pct:+.2f}%)",
            "goldPctStr": f"{gold_pct:+.2f}%",
            "goldPos": gold_chg >= 0,
            "silver1kg": f"{round(silver_1kg):,}",
            "silverChgStr": f"{'+' if silver_chg >= 0 else '-'}₹{abs(round(silver_chg))} ({silver_pct:+.2f}%)",
            "silverPctStr": f"{silver_pct:+.2f}%",
            "silverPos": silver_chg >= 0,
            "note": "Indicative India landed rate (excl. 3% GST & making charges)",
        }
    except Exception as e:
        print(f"Bullion error: {e}")
        return None

def get_stocks():
    stocks_out = []
    for symbol, name, sector in NIFTY_STOCKS:
        try:
            t = yf.Ticker(symbol)
            hist = t.history(period="3mo")
            if len(hist) >= 2:
                curr = float(hist["Close"].iloc[-1])
                prev = float(hist["Close"].iloc[-2])
                vol = int(hist["Volume"].iloc[-1])
                chg = curr - prev
                pct = (chg / prev) * 100

                # Technical Trend Signal (20-day SMA vs Current Price)
                sma20 = float(hist["Close"].tail(20).mean())
                if curr > sma20 * 1.02:
                    signal = "Bullish Trend"
                elif curr < sma20 * 0.98:
                    signal = "Weak / Watch"
                else:
                    signal = "Neutral"

                vol_str = f"{vol/1_000_000:.2f}M" if vol >= 1_000_000 else f"{vol/1_000:.0f}K"

                stocks_out.append({
                    "name": name,
                    "symbol": symbol.replace(".NS", ""),
                    "sector": sector,
                    "price": f"{curr:,.2f}",
                    "raw_price": curr,
                    "chg": f"{chg:+.2f}",
                    "pct": f"{pct:+.2f}%",
                    "raw_pct": round(pct, 2),
                    "vol": vol_str,
                    "raw_vol": vol,
                    "pos": chg >= 0,
                    "signal": signal
                })
        except Exception as e:
            print(f"Stock error {symbol}: {e}")

    stocks_out.sort(key=lambda x: x["raw_pct"], reverse=True)
    return stocks_out

def get_news():
    items = []
    for url in RSS_FEEDS:
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:6]:
                items.append({
                    "title": entry.title,
                    "link": entry.link,
                    "time": entry.get("published", "Recent")
                })
        except Exception as e:
            print(f"RSS error {url}: {e}")
    return items[:10]

def main():
    now_ist = datetime.now(IST)
    stocks = get_stocks()
    payload = {
        "updated_at": now_ist.strftime("%d %b %Y, %I:%M %p IST"),
        "indices": get_indices(),
        "bullion": get_bullion(),
        "gainers": [s for s in stocks if s["pos"]][:20],
        "losers": sorted([s for s in stocks if not s["pos"]], key=lambda x: x["raw_pct"])[:20],
        "stocks": stocks,
        "news": get_news(),
    }
    with open("stocks.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"Updated stocks.json successfully with {len(stocks)} stocks and {len(payload['news'])} news items.")

if __name__ == "__main__":
    main()
