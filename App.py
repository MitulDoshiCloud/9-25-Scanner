import streamlit as st
import yfinance as yf
import pandas as pd
from datetime import datetime
import pytz

# --- 1. CONFIGURATION & CUSTOM CSS ---
st.set_page_config(page_title="Mitul Doshi's Intraday", layout="wide")

# Custom UI Styling (WhatsApp-style fonts, compact layout, specific colors, white background)
st.markdown("""
<style>
    html, body, [class*="css"] {
        font-family: system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif !important;
        background-color: #FFFFFF !important;
        color: #000000 !important;
    }
    .block-container {
        padding-top: 1rem !important;
        padding-bottom: 0rem !important;
        max-width: 95% !important;
    }
    header, #MainMenu, footer {visibility: hidden;}
    
    .main-title {color: #000080; font-weight: bold; font-size: 28px; margin-bottom: 0px;}
    .sub-title {color: #CC5500; font-weight: bold; font-size: 16px; margin-top: 5px; margin-bottom: 20px;}
    
    .stButton>button {
        font-weight: bold;
        border-radius: 5px;
        min-height: 40px;
        background-color: #f0f2f5;
        border: 1px solid #d1d7db;
        color: #000000;
    }
    .stButton>button:hover { border-color: #000080; color: #000080; }
    
    /* Custom Table Styling */
    .custom-table {width: 100%; border-collapse: collapse; margin-top: 10px; font-size: 14px;}
    .custom-table th, .custom-table td {border: 1px solid #ddd; padding: 8px; text-align: left;}
    .custom-table th {background-color: #f0f2f5; color: #000080;}
    .text-green {color: #004d00; font-weight: bold;}
    .text-maroon {color: #4d0000; font-weight: bold;}
</style>
""", unsafe_allow_html=True)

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

# --- 2. CORE PHASES ---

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

# --- 3. UI LAYOUT ---

st.markdown('<div class="main-title">Mitul Doshi\'s Stocks for the day</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-title">Check at 9:29 | Trade at 9:30 | Exit at 3:15</div>', unsafe_allow_html=True)

col1, col2 = st.columns(2)

with col1:
    btn_sentiment = st.button("Market Sentiment", use_container_width=True)
with col2:
    btn_watchlist = st.button("Click for Today's watchlist", use_container_width=True)

if btn_sentiment:
    trend, price = phase1_market_trend()
    color = '#004d00' if trend == 'Positive' else '#4d0000'
    sentiment_html = f"<table class='custom-table' style='width:50%;'><tr><th>Nifty Spot</th><th>View</th></tr><tr><td style='font-weight:bold;'>{price}</td><td style='font-weight:bold; color:{color};'>{trend}</td></tr></table>"
    st.markdown(sentiment_html, unsafe_allow_html=True)

if btn_watchlist:
    with st.spinner("Checking Phase 1, 2, 3, 4..."):
        trend, price = phase1_market_trend()
        is_bullish = trend == "Positive"
        ranked_sectors = phase2_sector_selection(is_bullish)
        
        final_stocks = []
        if not ranked_sectors.empty:
            for idx, row in ranked_sectors.iterrows():
                if len(final_stocks) >= 6: break
                sector_sym = row['Sector Symbol']
                sector_name = row['Sector Name']
                
                passing_stocks = []
                for stock in SECTORS[sector_sym]:
                    if phase3_stock_check(stock, is_bullish):
                        passing_stocks.append(stock)
                
                needed = 6 - len(final_stocks)
                sector_rank_num = idx + 1
                
                if idx == 0:  
                    selection = passing_stocks[1:5]
                    for i, s in enumerate(selection): 
                        final_stocks.append({"Ticker": s, "Name": s.replace('.NS',''), "Sector": sector_name, "Rank": f"({sector_rank_num}/{i+2})"})
                elif idx == 1: 
                    if len(final_stocks) < 4:
                        selection = passing_stocks[0:needed]
                        for i, s in enumerate(selection): 
                            final_stocks.append({"Ticker": s, "Name": s.replace('.NS',''), "Sector": sector_name, "Rank": f"({sector_rank_num}/{i+1})"})
                    else:
                        selection = passing_stocks[1:1+needed]
                        for i, s in enumerate(selection): 
                            final_stocks.append({"Ticker": s, "Name": s.replace('.NS',''), "Sector": sector_name, "Rank": f"({sector_rank_num}/{i+2})"})
                else: 
                    selection = passing_stocks[0:needed]
                    for i, s in enumerate(selection): 
                        final_stocks.append({"Ticker": s, "Name": s.replace('.NS',''), "Sector": sector_name, "Rank": f"({sector_rank_num}/{i+1})"})

        ist = pytz.timezone('Asia/Kolkata')
        now = datetime.now(ist)
        date_str = now.strftime("%d-%b-%Y")
        time_str = now.strftime("%I:%M %p")
        color = '#004d00' if trend == 'Positive' else '#4d0000'

        top_table = f"<table class='custom-table' style='margin-bottom: 20px;'><tr><td colspan='2'><b>Date :</b> {date_str} | <b>Scan Time :</b> {time_str}</td></tr><tr><td colspan='2'><b>Nifty Spot :</b> {price} | <b>View :</b> <span style='color:{color}; font-weight:bold;'>{trend}</span></td></tr></table>"
        st.markdown(top_table, unsafe_allow_html=True)

        if len(final_stocks) > 0:
            table_html = "<table class='custom-table'><tr><th>Stock Name</th><th>NSE ID</th><th>Sector Name</th><th>Rank</th></tr>"
            for stock in final_stocks:
                table_html += f"<tr><td class='text-green'>{stock['Name']}</td><td class='text-green'>{stock['Ticker']}</td><td class='text-maroon'>{stock['Sector']}</td><td class='text-maroon'>{stock['Rank']}</td></tr>"
            table_html += "</table>"
            st.markdown(table_html, unsafe_allow_html=True)
        else:
            st.warning("No stocks passed the criteria today.")