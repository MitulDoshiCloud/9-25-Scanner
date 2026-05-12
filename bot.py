import yfinance as yf
import pandas as pd
from datetime import datetime
import pytz
import requests
import os

# --- 1. SECRETS & CONFIGURATION ---
# These are pulled securely from GitHub Actions
TELEGRAM_TOKEN = os.environ.get('TELEGRAM_TOKEN')
TELEGRAM_CHAT_ID = os.environ.get('TELEGRAM_CHAT_ID')

SECTORS = {
    '^CNXIT': ['TCS.NS', 'INFY.NS', 'HCLTECH.NS', 'WIPRO.NS', 'TECHM.NS', 'LTIM.NS', 'COFORGE.NS', 'PERSISTENT.NS', 'MPHASIS.NS'],
    '^CNXAUTO': ['TATAMOTORS.NS', 'M&M.NS', 'MARUTI.NS', 'BAJAJ-AUTO.NS', 'HEROMOTOCO.NS', 'TVSMOTOR.NS', 'EICHERMOT.NS', 'ASHOKLEY.NS', 'BHARATFORG.NS', 'MRF.NS', 'BOSCHLTD.NS'],
    '^CNXMETAL': ['TATASTEEL.NS', 'JSWSTEEL.NS', 'HINDALCO.NS', 'VEDL.NS', 'COALINDIA.NS', 'NMDC.NS', 'SAIL.NS', 'NATIONALUM.NS', 'JINDALSTEL.NS'],
    '^CNXPHARMA': ['SUNPHARMA.NS', 'CIPLA.NS', 'DRREDDY.NS', 'DIVISLAB.NS', 'LUPIN.NS', 'AUROPHARMA.NS', 'BIOCON.NS', 'TORNTPHARM.NS', 'ZYDUSLIFE.NS', 'ABBOTINDIA.NS', 'ALKEM.NS'],
    '^NSEBANK': ['HDFCBANK.NS', 'ICICIBANK.NS', 'SBIN.NS', 'AXISBANK.NS', 'KOTAKBANK.NS', 'INDUSINDBK.NS', 'PNB.NS', 'BANKBARODA.NS', 'FEDERALBNK.NS', 'IDFCFIRSTB.NS', 'BANDHANBNK.NS', 'AUBANK.NS'],
    '^CNXFMCG': ['ITC.NS', 'HUL.NS', 'NESTLEIND.NS', 'BRITANNIA.NS', 'TATACONSUM.NS', 'GODREJCP.NS', 'DABUR.NS', 'MARICO.NS', 'COLPAL.NS', 'UBL.NS', 'MCDOWELL-N.NS'],
    '^CNXENERGY': ['RELIANCE.NS', 'ONGC.NS', 'NTPC.NS', 'POWERGRID.NS', 'BPCL.NS', 'IOC.NS', 'TATAPOWER.NS', 'GAIL.NS', 'PETRONET.NS'],
    '^CNXREALTY': ['DLF.NS', 'GODREJPROP.NS', 'OBEROIRLTY.NS', 'PRESTIGE.NS'],
    '^CNXMEDIA': ['ZEEL.NS', 'SUNTV.NS', 'PVRINOX.NS']
}

# --- 2. CORE MATHEMATICS (Silenced) ---
def phase1_market_trend():
    nifty_daily = yf.download('^NSEI', period='5d', interval='1d', progress=False)
    nifty_1m = yf.download('^NSEI', period='1d', interval='1m', progress=False)
    if nifty_daily.empty or nifty_1m.empty: return "Unknown", 0
    prev_close = nifty_daily['Close'].iloc[-2].item()
    current = nifty_1m['Close'].iloc[-1].item()
    trend = "Positive" if current > prev_close else "Negative"
    return trend, round(current, 2)

def phase2_sector_selection(is_bullish):
    valid_sectors = []
    for sector_symbol in SECTORS.keys():
        daily = yf.download(sector_symbol, period='5d', interval='1d', progress=False)
        intra = yf.download(sector_symbol, period='1d', interval='1m', progress=False)
        if daily.empty or intra.empty: continue
        prev_close = daily['Close'].iloc[-2].item()
        current = intra['Close'].iloc[-1].item()
        passed = False
        if is_bullish and current > prev_close: passed = True
        elif not is_bullish and current < prev_close: passed = True
        if passed:
            clean_name = sector_symbol.replace('^CNX', 'Nifty ').replace('^NSE', 'Nifty ')
            pct_change = ((current - prev_close) / prev_close) * 100 
            valid_sectors.append({"Sector Symbol": sector_symbol, "Sector Name": clean_name, "Change %": pct_change})
    df = pd.DataFrame(valid_sectors)
    if not df.empty: df = df.sort_values(by="Change %", ascending=not is_bullish)
    return df

def phase3_stock_check(ticker, is_bullish):
    daily = yf.download(ticker, period='6mo', interval='1d', progress=False)
    intra5m = yf.download(ticker, period='5d', interval='5m', progress=False)
    if daily.empty or len(daily) < 50 or intra5m.empty: return False
    if isinstance(daily.columns, pd.MultiIndex): daily.columns = daily.columns.droplevel(1)
    if isinstance(intra5m.columns, pd.MultiIndex): intra5m.columns = intra5m.columns.droplevel(1)

    daily['EMA_20'] = daily['Close'].ewm(span=20, adjust=False).mean()
    daily['EMA_50'] = daily['Close'].ewm(span=50, adjust=False).mean()
    daily['EMA_200'] = daily['Close'].ewm(span=200, adjust=False).mean()
    curr_d = daily.iloc[-1]
    prev_d = daily.iloc[-2]
    prev_close = prev_d['Close'].item()

    dates = intra5m.index.normalize().unique()
    if len(dates) < 2: return False 
    today_data = intra5m[intra5m.index.normalize() == dates[-1]]
    if today_data.empty: return False
    first_5m = today_data.iloc[0]

    if is_bullish:
        candle_pass = (first_5m['Close'] > first_5m['Open']) and (first_5m['Close'] > prev_close)
        ema_pass = (curr_d['EMA_20'] > curr_d['EMA_50']) and (curr_d['EMA_50'] > curr_d['EMA_200'])
    else:
        candle_pass = (first_5m['Open'] > first_5m['Close']) and (first_5m['Close'] < prev_close)
        ema_pass = (curr_d['EMA_20'] < curr_d['EMA_50']) and (curr_d['EMA_50'] < curr_d['EMA_200'])
    return candle_pass and ema_pass

# --- 3. EXECUTION & TELEGRAM FORMATTING ---
def main():
    trend, price = phase1_market_trend()
    is_bullish = trend == "Positive"
    ranked_sectors = phase2_sector_selection(is_bullish)
    
    final_stocks = []
    if not ranked_sectors.empty:
        for idx, row in ranked_sectors.iterrows():
            if len(final_stocks) >= 6: break
            sector_sym = row['Sector Symbol']
            passing_stocks = [s for s in SECTORS[sector_sym] if phase3_stock_check(s, is_bullish)]
            
            needed = 6 - len(final_stocks)
            if idx == 0: selection = passing_stocks[1:5]
            elif idx == 1: selection = passing_stocks[0:needed] if len(final_stocks) < 4 else passing_stocks[1:1+needed]
            else: selection = passing_stocks[0:needed]
            
            for s in selection: final_stocks.append(s.replace('.NS', ''))

    # Time Setup
    ist = pytz.timezone('Asia/Kolkata')
    now = datetime.now(ist)
    date_str = now.strftime("%d-%b-%Y")
    day_str = now.strftime("%A")

    # Build the exact message requested
    msg = f"Date : {date_str}\n"
    msg += f"Day : {day_str}\n"
    msg += f"Nifty : {price} | View : {trend}\n\n"
    msg += "Today's Watch List:\n"
    
    if final_stocks:
        for stock in final_stocks:
            msg += f"{stock}\n"
    else:
        msg += "No stocks passed the criteria today.\n"
        
    msg += "\nTrade Execution time 9:30 AM"

    # Send to Telegram
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": msg}
    requests.post(url, data=payload)

if __name__ == "__main__":
    main()