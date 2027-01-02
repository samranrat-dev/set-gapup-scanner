import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import google.generativeai as genai
from PIL import Image
import json
import re
import os
import time
from datetime import datetime, timedelta
from stocks_config import SET50_LIST, SET100_ONLY, MAI_LIST, MANUAL_SECTOR_MAP, STOCK_NAMES
from us_stocks_config import US_GROWTH_LIST, US_DIVIDEND_LIST, US_ALL_LIST, US_STOCK_NAMES, US_SECTOR_MAP

st.set_page_config(
    page_title="SET Gap-Up Scanner Pro",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# --- CSS สำหรับจัดปุ่มแท็บ 2x2 บนมือถือ ---
st.markdown("""
<style>
div[data-testid="stRadio"] > label {
    display: none !important;
}
div[data-testid="stRadio"] div[role="radiogroup"] {
    display: grid !important;
    grid-template-columns: 1fr 1fr !important;
    gap: 8px !important;
}
div[data-testid="stRadio"] div[role="radiogroup"] label {
    display: flex !important;
    justify-content: center !important;
    align-items: center !important;
    background-color: #f0f2f6 !important;
    border-radius: 10px !important;
    padding: 10px 6px !important;
    margin: 0 !important;
    border: 1px solid #d9dce3 !important;
    font-weight: 600 !important;
    font-size: 0.90rem !important;
    text-align: center !important;
    cursor: pointer !important;
    width: 100% !important;
}
div[data-testid="stRadio"] div[role="radiogroup"] label > div:first-child {
    display: none !important;
}
div[data-testid="stRadio"] div[role="radiogroup"] label:has(input:checked) {
    background-color: #ff4b4b !important;
    color: white !important;
    border-color: #ff4b4b !important;
}
div[data-testid="stRadio"] div[role="radiogroup"] label p {
    margin: 0 !important;
    color: inherit !important;
    font-weight: 600 !important;
}
</style>
""", unsafe_allow_html=True)

def get_tick_size(price: float) -> float:
    if price < 2: return 0.01
    elif price < 5: return 0.02
    elif price < 10: return 0.05
    elif price < 25: return 0.10
    elif price < 100: return 0.25
    elif price < 200: return 0.50
    elif price < 400: return 1.00
    else: return 2.00

def round_to_set_tick(price: float) -> float:
    tick = get_tick_size(price)
    return round(round(price / tick) * tick, 2)

def get_stock_category(symbol: str, price: float, rvol: float, value_mb: float, chg_pct: float, high: float, low: float):
    sym = symbol.replace(".BK", "").upper()
    if sym in SET50_LIST:
        cat = "🔵 SET50"
    elif sym in SET100_ONLY:
        cat = "🟢 SET100"
    elif sym in MAI_LIST:
        cat = "🟣 mai"
    else:
        cat = "⚪ SET (ทั่วไป)"

    swing_pct = ((high - low) / low) * 100 if low > 0 else 0
    is_speculative = (
        (price < 2.0 and rvol >= 3.0) or
        (value_mb < 80 and abs(chg_pct) >= 6.0) or
        (swing_pct >= 9.0 and rvol >= 3.5)
    )
    if is_speculative:
        return f"{cat} | ⚠️ เสี่ยงหุ้นซิ่ง/ปั่น"
    return cat

def get_data_freshness_badge(date_str: str):
    if not date_str:
        return "warning", "⚠️ ไม่ทราบวันที่ข้อมูล"
    try:
        now_th = datetime.utcnow() + timedelta(hours=7)
        today_th = now_th.date()
        data_date = datetime.strptime(date_str[:10], "%Y-%m-%d").date()

        latest_trading_day = today_th
        if now_th.hour < 10:
            latest_trading_day -= timedelta(days=1)

        if latest_trading_day.weekday() == 5:
            latest_trading_day -= timedelta(days=1)
        elif latest_trading_day.weekday() == 6:
            latest_trading_day -= timedelta(days=2)

        if data_date >= latest_trading_day:
            return "success", f"🟢 **ข้อมูลล่าสุด** (`{data_date}`)"

        missing_bdays = 0
        cur = data_date + timedelta(days=1)
        while cur <= latest_trading_day:
            if cur.weekday() < 5:
                missing_bdays += 1
            cur += timedelta(days=1)

        if missing_bdays == 1:
            return "warning", f"🟡 **ข้อมูลช้าไป 1 วันทำการ** (`{data_date}`)"
        else:
            return "error", f"🔴 **ข้อมูลเก่า: ช้าไป {missing_bdays} วันทำการ** (`{data_date}`) — ระวังข้อมูลไม่เป็นปัจจุบัน!"
    except Exception:
        return "info", f"ℹ️ ข้อมูลวันที่ `{date_str}`"

def format_rr(rr_val: float) -> str:
    if rr_val >= 1.5:
        return f":green[**1 : {rr_val:.2f}** (≥1.5 คุ้มมาก)]"
    elif rr_val >= 1.0:
        return f":orange[**1 : {rr_val:.2f}** (1.0–1.49 พอใช้)]"
    else:
        return f":red[**1 : {rr_val:.2f}** (<1.0 ไม่คุ้ม)]"

@st.cache_data(ttl=600)
def get_set_index_status():
    for sym in ["^SET.BK", "TDEX.BK"]:
        try:
            df = yf.Ticker(sym).history(period="10d")
            if df is not None and not df.empty:
                closes = df['Close'].dropna()
                if len(closes) >= 2:
                    last_close = float(closes.iloc[-1])
                    prev_close = float(closes.iloc[-2])
                    if np.isnan(last_close) or np.isnan(prev_close) or prev_close == 0:
                        continue
                    last_date = closes.index[-1].strftime("%Y-%m-%d")
                    chg = last_close - prev_close
                    chg_pct = (chg / prev_close) * 100
                    label = "SET" if sym == "^SET.BK" else "SET (อ้างอิง TDEX)"
                    return last_close, chg, chg_pct, f"{label} • {last_date}"
        except Exception:
            continue

    cache_path = "data_cache/set_status.json"
    if os.path.exists(cache_path):
        try:
            with open(cache_path, "r", encoding="utf-8") as f:
                s = json.load(f)
            if s.get("price") is not None:
                return s["price"], s["chg"], s["chg_pct"], f"{s['label']} • {s.get('date','')} (แคช)"
        except Exception:
            pass
    return None, 0.0, 0.0, "SET"

def calc_trade_plan(entry_price: float, today_low: float, atr: float = 0.0, tp1_pct: float = 2.5, tp2_pct: float = 5.0, sl_pct: float = 2.5):
    raw_tp1 = entry_price * (1 + tp1_pct / 100.0)
    if atr > 0:
        raw_tp1 = max(raw_tp1, entry_price + (atr * 0.8))
    tp1 = round_to_set_tick(raw_tp1)
    if tp1 <= entry_price:
        tp1 = round_to_set_tick(entry_price * 1.015)

    raw_tp2 = entry_price * (1 + tp2_pct / 100.0)
    tp2 = round_to_set_tick(max(raw_tp2, tp1 * 1.02))

    raw_sl_pct = entry_price * (1 - sl_pct / 100.0)
    sl_candidate = max(raw_sl_pct, today_low * 0.995) if today_low < entry_price else raw_sl_pct
    sl = round_to_set_tick(sl_candidate)
    if sl >= entry_price:
        sl = round_to_set_tick(entry_price * (1 - sl_pct / 100.0))

    gain1_pct = ((tp1 - entry_price) / entry_price) * 100
    gain2_pct = ((tp2 - entry_price) / entry_price) * 100
    loss_pct = ((sl - entry_price) / entry_price) * 100
    risk = entry_price - sl
    reward1 = tp1 - entry_price
    rr = (reward1 / risk) if risk > 0 else 0
    return {"tp1": tp1, "gain1_pct": gain1_pct, "tp2": tp2, "gain2_pct": gain2_pct, "sl": sl, "loss_pct": loss_pct, "rr": rr}

def find_resistances(df, current_price: float):
    r_20d = float(df['High'].tail(20).max())
    r_60d = float(df['High'].tail(60).max())
    r_120d = float(df['High'].tail(120).max())

    candidates = sorted(list(set([
        round_to_set_tick(r) for r in [r_20d, r_60d, r_120d]
        if r > current_price * 1.005
    ])))

    r1 = candidates[0] if len(candidates) >= 1 else None
    r2 = candidates[1] if len(candidates) >= 2 else None
    return r1, r2

def calculate_indicators(df):
    df = df.copy()
    df['EMA20'] = df['Close'].ewm(span=20, adjust=False).mean()
    df['EMA50'] = df['Close'].ewm(span=50, adjust=False).mean()
    delta = df['Close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss.replace(0, np.nan)
    df['RSI14'] = 100 - (100 / (1 + rs))
    ema12 = df['Close'].ewm(span=12, adjust=False).mean()
    ema26 = df['Close'].ewm(span=26, adjust=False).mean()
    df['MACD'] = ema12 - ema26
    df['Signal'] = df['MACD'].ewm(span=9, adjust=False).mean()
    df['Hist'] = df['MACD'] - df['Signal']
    df['AvgVol10D'] = df['Volume'].shift(1).rolling(window=10).mean()
    df['AvgVol3D'] = df['Volume'].shift(1).rolling(window=3).mean()
    df['High20D'] = df['High'].shift(1).rolling(window=20).max()
    prev_close = df['Close'].shift(1)
    tr = pd.concat([
        df['High'] - df['Low'],
        (df['High'] - prev_close).abs(),
        (df['Low'] - prev_close).abs()
    ], axis=1).max(axis=1)
    df['ATR14'] = tr.rolling(window=14).mean()
    return df

def extract_streaming_data(image: Image.Image, api_keys: list):
    prompt = """
    Extract stock data from this Thai Streaming app screenshot.
    Return ONLY a valid JSON object (no markdown, no explanation) with these exact keys:
    {
      "symbol": "string (e.g. CK)",
      "price": float (Last/Close price),
      "high": float,
      "low": float,
      "average": float,
      "change_pct": float (percentage change today, e.g. 2.49 or -1.2),
      "volume": float (total volume in shares),
      "value_k": float (Value(K) in thousand baht),
      "bid_volumes": [list of 5 floats for Bid Volume column],
      "offer_volumes": [list of 5 floats for Offer Volume column]
    }
    """
    last_error = None
    for idx, key in enumerate(api_keys, start=1):
        try:
            genai.configure(api_key=key.strip())
            model = genai.GenerativeModel("gemini-3.5-flash-lite")
            response = model.generate_content([prompt, image])
            text = response.text.strip()
            match = re.search(r"\{.*\}", text, re.DOTALL)
            if match:
                return json.loads(match.group(0)), idx
        except Exception as e:
            last_error = e
            continue
    raise Exception(f"ลองครบทั้ง {len(api_keys)} API Key แล้วยังไม่สำเร็จ: {last_error}")

def get_auto_pe_and_mos(sector_str: str, symbol: str = ""):
    """คืนค่า (auto_pe, auto_mos_pct, sector_label)"""
    sec = (sector_str or "").lower()
    if not sec and symbol:
        sec = MANUAL_SECTOR_MAP.get(symbol.replace(".BK", "").upper(), "")

    if any(k in sec for k in ["energy", "basic material"]):
        return 8, 20, "พลังงาน/โภคภัณฑ์"
    elif "financial" in sec:
        return 9, 15, "การเงิน/ธนาคาร"
    elif "real estate" in sec:
        return 7, 15, "อสังหาฯ"
    elif "utilit" in sec:
        return 12, 10, "สาธารณูปโภค/โรงไฟฟ้า"
    elif any(k in sec for k in ["health", "tech"]):
        return 18, 10, "การแพทย์/เทคฯ"
    else:
        return 15, 12, "ทั่วไป/ค้าปลีก"

def _get_stmt_row(df: pd.DataFrame, keys: list):
    if df is None or df.empty:
        return None
    for k in keys:
        if k in df.index:
            s = df.loc[k].dropna()
            if len(s) >= 1:
                return s
    return None

def calc_conservative_dcf_per_share(fcf: float, shares: float, growth_rate: float = 0.03, discount_rate: float = 0.10):
    """คิดมูลค่าหุ้นจากกระแสเงินสดอิสระจริง (Owner Earnings / DCF แบบระมัดระวัง)"""
    if not fcf or fcf <= 0 or not shares or shares <= 0:
        return None
    fcf_per_share = fcf / shares
    pv_10y = 0.0
    cf = fcf_per_share
    for yr in range(1, 11):
        cf = cf * (1 + growth_rate)
        pv_10y += cf / ((1 + discount_rate) ** yr)
    # Terminal Value แบบระมัดระวัง (10x FCF ปีที่ 10 คิดลดกลับมาปัจจุบัน)
    pv_terminal = (cf * 10.0) / ((1 + discount_rate) ** 10)
    return float(pv_10y + pv_terminal)

def fetch_fundamentals_with_fallback(sym: str):
    """ดึงข้อมูลพื้นฐาน + งบการเงินสำรอง + FCF + ROE สไตล์วอร์เรน บัฟเฟตต์"""
    tkr = yf.Ticker(f"{sym}.BK")
    info = {}
    try:
        info = tkr.info or {}
    except Exception:
        info = {}

    price = info.get("currentPrice") or info.get("regularMarketPrice")
    if not price:
        try:
            fi = tkr.fast_info
            price = getattr(fi, "last_price", None) or getattr(fi, "previous_close", None)
        except Exception:
            pass
    if not price:
        hist = tkr.history(period="5d")
        if hist is not None and not hist.empty:
            price = float(hist["Close"].dropna().iloc[-1])

    if not price or np.isnan(price):
        return None

    eps = info.get("trailingEps")
    fwd_eps = info.get("forwardEps")
    bvps = info.get("bookValue")
    pe = info.get("trailingPE")
    pbv = info.get("priceToBook")
    div_yield = info.get("dividendYield")
    div_rate = info.get("dividendRate")
    if div_rate is None or div_rate == 0:
        try:
            divs = tkr.dividends
            if divs is not None and not divs.empty:
                one_year_ago = pd.Timestamp.now(tz=divs.index.tz) - pd.Timedelta(days=365)
                recent_divs = divs[divs.index >= one_year_ago]
                if not recent_divs.empty:
                    div_rate = float(recent_divs.sum())
                    if div_yield is None and price > 0:
                        div_yield = (div_rate / float(price)) * 100.0
        except Exception:
            pass
    analyst_target = info.get("targetMeanPrice")
    sector = info.get("sector", "")
    company_name = STOCK_NAMES.get(sym.replace(".BK", "").upper()) or info.get("shortName") or info.get("longName") or ""
    rev_growth = info.get("revenueGrowth")
    earn_growth = info.get("earningsGrowth")
    de_ratio = info.get("debtToEquity")
    op_cf = info.get("operatingCashflow")
    fcf = info.get("freeCashflow")
    roe = info.get("returnOnEquity")
    shares = info.get("sharesOutstanding")
    if not shares:
        try:
            shares = getattr(tkr.fast_info, "shares", None)
        except Exception:
            shares = None

    used_fallback = False

    # ดึงงบการเงินโดยตรงเมื่อ info ขาดข้อมูลสำคัญ หรือต้องการคำนวณ FCF/ROE
    if (eps is None and bvps is None and analyst_target is None) or (fcf is None) or (roe is None):
        if eps is None and bvps is None and analyst_target is None:
            used_fallback = True
        try:
            inc = tkr.income_stmt
            bal = tkr.balance_sheet
            cf = tkr.cashflow

            ni_row = _get_stmt_row(inc, ["Net Income", "Net Income Common Stockholders", "Normalized Income"])
            rev_row = _get_stmt_row(inc, ["Total Revenue", "Operating Revenue"])
            eps_row = _get_stmt_row(inc, ["Diluted EPS", "Basic EPS"])

            if eps is None:
                if eps_row is not None:
                    eps = float(eps_row.iloc[0])
                elif ni_row is not None and shares and shares > 0:
                    eps = float(ni_row.iloc[0]) / float(shares)

            if rev_growth is None and rev_row is not None and len(rev_row) >= 2 and rev_row.iloc[1] != 0:
                rev_growth = float((rev_row.iloc[0] - rev_row.iloc[1]) / abs(rev_row.iloc[1]))

            if earn_growth is None and ni_row is not None and len(ni_row) >= 2 and ni_row.iloc[1] != 0:
                earn_growth = float((ni_row.iloc[0] - ni_row.iloc[1]) / abs(ni_row.iloc[1]))

            eq_row = _get_stmt_row(bal, ["Stockholders Equity", "Total Equity Gross Minority Interest", "Common Stock Equity"])
            debt_row = _get_stmt_row(bal, ["Total Debt", "Long Term Debt"])

            if bvps is None and eq_row is not None and shares and shares > 0:
                bvps = float(eq_row.iloc[0]) / float(shares)

            if roe is None and ni_row is not None and eq_row is not None and eq_row.iloc[0] > 0:
                roe = float(ni_row.iloc[0]) / float(eq_row.iloc[0])

            if de_ratio is None and eq_row is not None and debt_row is not None and eq_row.iloc[0] > 0:
                de_ratio = float(debt_row.iloc[0] / eq_row.iloc[0]) * 100.0

            ocf_row = _get_stmt_row(cf, ["Operating Cash Flow", "Total Cash From Operating Activities"])
            capex_row = _get_stmt_row(cf, ["Capital Expenditure", "Purchase Of PPE"])
            fcf_row = _get_stmt_row(cf, ["Free Cash Flow"])

            if op_cf is None and ocf_row is not None:
                op_cf = float(ocf_row.iloc[0])

            if fcf is None:
                if fcf_row is not None:
                    fcf = float(fcf_row.iloc[0])
                elif op_cf is not None and capex_row is not None:
                    # ในงบ Yahoo CapEx มักเป็นค่าติดลบ
                    fcf = float(op_cf) - abs(float(capex_row.iloc[0]))

            if pe is None and eps and eps > 0:
                pe = float(price) / float(eps)
            if pbv is None and bvps and bvps > 0:
                pbv = float(price) / float(bvps)
        except Exception:
            pass

    dcf_val = calc_conservative_dcf_per_share(fcf, shares)

    return {
        "price": float(price),
        "eps": eps, "fwd_eps": fwd_eps, "bvps": bvps,
        "pe": pe, "pbv": pbv, "div_yield": div_yield,
        "analyst_target": analyst_target, "sector": sector,
        "rev_growth": rev_growth, "earn_growth": earn_growth,
        "de_ratio": de_ratio, "op_cf": op_cf,
        "fcf": fcf, "roe": roe, "dcf_val": dcf_val,
        "div_rate": div_rate,
        "name": company_name,
        "used_fallback": used_fallback
    }
def get_us_auto_pe_and_mos(sector_str: str, symbol: str = ""):
    sec = (sector_str or "").lower()
    if not sec and symbol:
        sec = US_SECTOR_MAP.get(symbol.upper(), "")
    if any(k in sec for k in ["energy", "basic material"]):
        return 11, 15, "Energy/Materials"
    elif "financial" in sec:
        return 13, 15, "Financials"
    elif "real estate" in sec:
        return 14, 15, "Real Estate/REIT"
    elif "utilit" in sec:
        return 16, 10, "Utilities"
    elif any(k in sec for k in ["tech", "communication"]):
        return 25, 12, "Tech/Growth"
    elif "health" in sec:
        return 20, 12, "Healthcare"
    else:
        return 18, 12, "Consumer/General"

def fetch_us_fundamentals(sym: str):
    tkr = yf.Ticker(sym)
    info = {}
    try:
        info = tkr.info or {}
    except Exception:
        pass
    price = info.get("currentPrice") or info.get("regularMarketPrice")
    if not price:
        hist = tkr.history(period="5d")
        if hist is not None and not hist.empty:
            price = float(hist["Close"].dropna().iloc[-1])
    if not price or np.isnan(price):
        return None

    div_yield = info.get("dividendYield")
    div_rate = info.get("dividendRate")
    if (div_rate is None or div_rate == 0):
        try:
            divs = tkr.dividends
            if divs is not None and not divs.empty:
                one_year_ago = pd.Timestamp.now(tz=divs.index.tz) - pd.Timedelta(days=365)
                recent = divs[divs.index >= one_year_ago]
                if not recent.empty:
                    div_rate = float(recent.sum())
                    if div_yield is None:
                        div_yield = (div_rate / float(price)) * 100.0
        except Exception:
            pass

    shares = info.get("sharesOutstanding")
    fcf = info.get("freeCashflow")
    dcf_val = calc_conservative_dcf_per_share(fcf, shares, growth_rate=0.06, discount_rate=0.10)

    return {
        "name": US_STOCK_NAMES.get(sym.upper()) or info.get("shortName") or info.get("longName") or "",
        "price": float(price),
        "eps": info.get("trailingEps"),
        "fwd_eps": info.get("forwardEps"),
        "bvps": info.get("bookValue"),
        "pe": info.get("trailingPE"),
        "pbv": info.get("priceToBook"),
        "div_yield": div_yield,
        "div_rate": div_rate,
        "analyst_target": info.get("targetMeanPrice"),
        "sector": info.get("sector", ""),
        "rev_growth": info.get("revenueGrowth"),
        "earn_growth": info.get("earningsGrowth"),
        "de_ratio": info.get("debtToEquity"),
        "op_cf": info.get("operatingCashflow"),
        "fcf": fcf,
        "roe": info.get("returnOnEquity"),
        "dcf_val": dcf_val
    }


# --- เมนูด้านข้าง (Sidebar) ---
with st.sidebar:
    st.header("⚙️ ตั้งค่า")
    default_keys = st.secrets.get("GEMINI_API_KEYS", st.secrets.get("GEMINI_API_KEY", ""))
    gemini_api_keys_raw = st.text_input(
        "Gemini API Keys (ใส่ได้หลายอัน คั่นด้วยลูกน้ำ ,)",
        type="password",
        value=default_keys
    )
    api_keys_list = [k.strip() for k in gemini_api_keys_raw.split(",") if k.strip()]
    st.caption(f"โหลดไว้ทั้งหมด **{len(api_keys_list)}** คีย์ (สลับอัตโนมัติถ้าอันแรกเต็ม)")
    st.divider()

    st.subheader("📂 กลุ่มหุ้นที่ต้องการสแกน")
    scan_group = st.selectbox(
        "เลือกกลุ่มหุ้น",
        options=[
            "SET100 (ค่าตั้งต้น - แนะนำ)",
            "SET50 (เฉพาะหุ้นใหญ่ 50 ตัว)",
            "mai (หุ้นเล็ก/เติบโต)",
            "SET100 + mai (ทั้งหมด ~140 ตัว)",
            "กำหนดเอง (Watchlist ส่วนตัว)"
        ],
        index=3
    )
    is_custom_mode = scan_group.startswith("กำหนดเอง")

    if scan_group.startswith("SET50"):
        selected_universe = [f"{s}.BK" for s in sorted(SET50_LIST)]
    elif scan_group.startswith("mai"):
        selected_universe = [f"{s}.BK" for s in sorted(MAI_LIST)]
    elif scan_group.startswith("SET100 + mai"):
        selected_universe = [f"{s}.BK" for s in sorted(SET50_LIST | SET100_ONLY | MAI_LIST)]
    elif is_custom_mode:
        custom_raw = st.text_input(
            "พิมพ์ชื่อหุ้นคั่นด้วยลูกน้ำ (,)",
            value="",
            placeholder="เช่น PTT, KBANK, MBK, PSL"
        )
        selected_universe = [f"{s.strip().upper()}.BK" for s in custom_raw.split(",") if s.strip()]
        st.success("✨ **โหมดดูหุ้นเอง:** ยกเลิกตัวกรองทั้งหมดให้อัตโนมัติ แสดงข้อมูลครบทุกตัวที่พิมพ์")
    else:
        selected_universe = [f"{s}.BK" for s in sorted(SET50_LIST | SET100_ONLY)]

    st.caption(f"จำนวนหุ้นที่จะสแกนรอบนี้: **{len(selected_universe)}** ตัว")
    st.divider()

    st.subheader("🎯 เป้ากำไร / จุดตัดขาดทุน")
    tp1_setting = st.slider("เป้าเปิดโดดปลอดภัย TP1 (%)", 1.0, 5.0, 2.5, step=0.5)
    tp2_setting = st.slider("เป้าวิ่งแรง TP2 (%)", 3.0, 10.0, 5.0, step=0.5)
    sl_setting = st.slider("จุดยอมแพ้ Stop Loss (%)", 1.0, 5.0, 2.5, step=0.5)

    if not is_custom_mode:
        st.divider()
        st.subheader("🛡️ กรองช่วงการบวก (กันดอย)")
        min_chg_pct = st.number_input("บวกขั้นต่ำ (%)", 0.0, 5.0, 0.5, step=0.5)
        max_chg_pct = st.number_input("บวกสูงสุดไม่เกิน (%)", 3.0, 15.0, 6.5, step=0.5)
        st.divider()
        min_score = st.slider("คะแนนขั้นต่ำ (แท็บ 1)", 50, 95, 75, step=5)
        min_val = st.number_input("มูลค่าซื้อขายขั้นต่ำ (ล้านบาท)", 5, 500, 30, step=10)
        max_picks = st.selectbox("จำนวน Top Picks", [1, 2, 3, 5], index=2)
        st.divider()
        st.subheader("🔥 เกณฑ์คัด VCP (แท็บ 4)")
        vcp_mode = st.radio(
            "สภาวะตลาด (ตั้งค่าอัตโนมัติ)",
            options=[
                "🟢 ตลาดดี/เขียว (R:R ≥ 1.5, ≤ 5 วัน)",
                "🟡 ตลาดซึม/เหลือง (R:R ≥ 1.2, ≤ 7 วัน)",
                "⚙️ ปรับเอง"
            ],
            index=1
        )
        if vcp_mode.startswith("🟢"):
            vcp_min_rr, vcp_max_days = 1.5, 5
            st.caption("ตั้งค่าอัตโนมัติ: **R:R ≥ 1.5** และ **ถึงเป้า ≤ 5 วัน**")
        elif vcp_mode.startswith("🟡"):
            vcp_min_rr, vcp_max_days = 1.2, 7
            st.caption("ตั้งค่าอัตโนมัติ: **R:R ≥ 1.2** และ **ถึงเป้า ≤ 7 วัน**")
        else:
            vcp_min_rr = st.slider("R:R ขั้นต่ำ (VCP)", 0.8, 3.0, 1.2, step=0.1)
            vcp_max_days = st.slider("ระยะเวลาถึงเป้าสูงสุด (วัน)", 2, 10, 7, step=1)
    else:
        min_chg_pct, max_chg_pct = -100.0, 100.0
        min_score, min_val, max_picks = 0, 0.0, len(selected_universe)
        vcp_min_rr, vcp_max_days = 0.0, 99

# --- ส่วนหัว + แถบเตือนสภาวะตลาดรวม SET Index ---
market_mode = st.radio(
    "เลือกตลาดหุ้น",
    options=["🇹🇭 ตลาดหุ้นไทย (SET / mai)", "🇺🇸 ตลาดหุ้นสหรัฐฯ (S&P / Nasdaq / ปันผล)"],
    horizontal=True,
    label_visibility="collapsed"
)

if market_mode.startswith("🇺🇸"):
    # --- วางโค้ดส่วนหน้าหุ้นสหรัฐฯ (ที่เคยอยู่ใน else:) ทั้งหมดไว้ตรงนี้ ---
    st.markdown("<h4 style='margin-top:0;'>🇺🇸 US Deep Value Scanner (S&P 500 / Nasdaq / ปันผล)</h4>", unsafe_allow_html=True)
    # แสดงดัชนี S&P 500
    try:
        spy_df = yf.Ticker("^GSPC").history(period="5d")
        if spy_df is not None and len(spy_df) >= 2:
            c_now, c_prev = float(spy_df["Close"].iloc[-1]), float(spy_df["Close"].iloc[-2])
            c_pct = ((c_now - c_prev) / c_prev) * 100
            if c_pct >= 0:
                st.success(f"🟢 **S&P 500:** {c_now:,.2f} ({c_now-c_prev:+.2f} / {c_pct:+.2f}%)")
            else:
                st.warning(f"🟡 **S&P 500:** {c_now:,.2f} ({c_now-c_prev:+.2f} / {c_pct:+.2f}%)")
    except Exception:
        pass

    us_col1, us_col2 = st.columns(2)
    with us_col1:
        us_group = st.selectbox(
            "กลุ่มหุ้นสหรัฐฯ",
            ["ทั้งหมด (Growth + Dividend)", "🚀 Tech & Growth", "💰 Blue-Chip & ปันผล", "✍️ พิมพ์ชื่อหุ้นเอง"]
        )
    with us_col2:
        us_top_n = st.selectbox("แสดงสูงสุด (ตัว)", [5, 10, 15, 20], index=1, key="us_top_n")

    if us_group.startswith("✍️"):
        us_custom_raw = st.text_input("พิมพ์ชื่อหุ้นสหรัฐฯ (คั่นด้วยลูกน้ำ ,)", value="AAPL, MSFT, KO, O, NVDA")
        us_universe = [s.strip().upper() for s in us_custom_raw.split(",") if s.strip()]
        is_us_auto = False
    elif us_group.startswith("🚀"):
        us_universe = US_GROWTH_LIST
        is_us_auto = True
    elif us_group.startswith("💰"):
        us_universe = US_DIVIDEND_LIST
        is_us_auto = True
    else:
        us_universe = US_ALL_LIST
        is_us_auto = True

    if st.button("🔍 สแกนเจาะลึกหุ้นสหรัฐฯ ทันที", type="primary", use_container_width=True):
        us_results = []
        prog = st.progress(0, text="กำลังดึงข้อมูลหุ้นสหรัฐฯ...")
        for i, sym in enumerate(us_universe):
            prog.progress((i + 1) / len(us_universe), text=f"วิเคราะห์ {sym} ({i+1}/{len(us_universe)})...")
            try:
                d = fetch_us_fundamentals(sym)
                if not d:
                    continue
                price = d["price"]
                auto_pe, auto_mos, sector_label = get_us_auto_pe_and_mos(d["sector"], sym)
                # คำนวณ % ปันผลสดจาก เงินปันผลจริง / ราคาตลาด (แก้บั๊ก Yahoo ส่ง 0.74 แล้วโดนคูณ 100 เป็น 74%)

                if d["div_rate"] and d["div_rate"] > 0 and price > 0:
                    fixed_div = (d["div_rate"] / price) * 100.0
                else:
                    fixed_div = None
                is_div = (fixed_div is not None and fixed_div >= 3.0)
                stock_style = "💰 สายปันผล" if is_div else "🚀 สายเติบโต"

                # Target Yield สำหรับหุ้นสหรัฐฯ (3.8%–4.5%)
                target_y = 4.5 if sector_label in ["Real Estate/REIT", "Utilities", "Energy/Materials"] else 3.8
                ddm_val = float(d["div_rate"] / (target_y / 100.0)) if (is_div and d["div_rate"] and d["div_rate"] > 0) else None
                used_eps = d["fwd_eps"] if (d["fwd_eps"] and d["fwd_eps"] > 0) else d["eps"]
                pe_val = float(used_eps * auto_pe) if (used_eps and used_eps > 0) else None
                dcf_val = d["dcf_val"]
                if sector_label == "Financials" or (dcf_val and dcf_val > price * 3.0):
                    dcf_val = None

                if is_div:
                    cands = [v for v in [ddm_val, pe_val, d["analyst_target"]] if v and v > 0]
                else:
                    cands = [v for v in [pe_val, dcf_val, d["analyst_target"]] if v and v > 0]

                fair_value = float(np.mean(cands)) if cands else None
                mos_pct = ((fair_value - price) / price) * 100 if fair_value else None

                if is_us_auto and (mos_pct is None or mos_pct < auto_mos):
                    continue

                # ดึงกราฟ EMA50 / RSI14
                ema50_val, rsi14_val, is_below = None, None, False
                try:
                    hdf = yf.Ticker(sym).history(period="6mo")
                    if hdf is not None and len(hdf) >= 50:
                        hdf = calculate_indicators(hdf.dropna())
                        ema50_val = float(hdf["EMA50"].iloc[-1])
                        rsi14_val = float(hdf["RSI14"].iloc[-1])
                        is_below = price < ema50_val
                except Exception:
                    pass

                us_results.append({
                    "Symbol": sym, "Name": d["name"], "Sector": sector_label,
                    "Style": stock_style, "IsDiv": is_div, "Price": price,
                    "FairValue": fair_value, "MOS": mos_pct, "AutoMOS": auto_mos,
                    "AutoPE": auto_pe, "PEVal": pe_val, "DCFVal": dcf_val,
                    "DDMVal": ddm_val, "TargetY": target_y, "Analyst": d["analyst_target"],
                    "PE": d["pe"], "ROE": d["roe"], "DivRate": d["div_rate"], "DivYield": fixed_div,
                    "EMA50": ema50_val, "RSI14": rsi14_val, "IsBelow": is_below
                })
            except Exception:
                continue
        prog.empty()
        us_results.sort(key=lambda x: (not x["IsBelow"], x["MOS"] if x["MOS"] else -999), reverse=True)
        st.session_state["us_scan_results"] = us_results[:us_top_n]

    us_saved = st.session_state.get("us_scan_results")
    if us_saved is not None:
        if not us_saved:
            st.warning("🛑 ยังไม่พบหุ้นสหรัฐฯ ที่ผ่านเกณฑ์ส่วนลดในรอบนี้ครับ")
        else:
            st.caption(f"พบหุ้นสหรัฐฯ ที่น่าสนใจ **{len(us_saved)}** ตัว")
            for r in us_saved:
                with st.container(border=True):
                    st.markdown(f"### {r['Symbol']} · {r['Style']} · {r['Sector']} — `${r['Price']:,.2f}`")
                    if r["Name"]:
                        st.caption(f"🏢 **{r['Name']}**")
                    if r["FairValue"] and r["MOS"] is not None:
                        badge = f":green[**🟢 ถูกกว่ามูลค่า: {r['MOS']:+.1f}%**]" if r["MOS"] >= r["AutoMOS"] else f":orange[**🟡 ราคาเหมาะสม: {r['MOS']:+.1f}%**]"
                        st.markdown(f"**มูลค่าที่แท้จริง:** **`${r['FairValue']:,.2f}`** &nbsp;|&nbsp; {badge}")
                    if r["EMA50"]:
                        if r["IsBelow"]:
                            st.warning(f"📉 **ใต้ EMA50 (`${r['EMA50']:,.2f}`)** • RSI `{r['RSI14']:.1f}` (ระวังมีดหล่น)")
                        else:
                            st.success(f"📈 **เหนือ EMA50 (`${r['EMA50']:,.2f}`)** • RSI `{r['RSI14']:.1f}` (ขาขึ้น)")
                    if r["DivYield"]:
                        dr = f"${r['DivRate']:.2f}/หุ้น" if r["DivRate"] else "-"
                        st.info(f"💰 **ปันผลต่อปี:** **`{dr}`** (**`{r['DivYield']:.2f}%`**)")
                    c1, c2, c3 = st.columns(3)
                    c1.metric(f"P/E {r['AutoPE']}x", f"${r['PEVal']:,.2f}" if r["PEVal"] else "-")
                    if r["IsDiv"]:
                        c2.metric(f"Yield {r['TargetY']:.1f}%", f"${r['DDMVal']:,.2f}" if r["DDMVal"] else "-")
                    else:
                        c2.metric("DCF", f"${r['DCFVal']:,.2f}" if r["DCFVal"] else "-")
                    c3.metric("เป้าโบรคฯ", f"${r['Analyst']:,.2f}" if r["Analyst"] else "-")
    st.stop()  # จบการทำงานของหน้านี้ทันที ไม่วิ่งลงไปทำโค้ดหุ้นไทยด้านล่าง!	
st.markdown("<h4 style='margin-top:0; margin-bottom:0.4rem; white-space:nowrap;'>🚀 SET Gap-Up Scanner Pro</h4>", unsafe_allow_html=True)
set_val, set_chg, set_chg_pct, set_label = get_set_index_status()
if set_val is not None:
    date_match = re.search(r"\d{4}-\d{2}-\d{2}", set_label)
    freshness_tag = ""
    if date_match:
        _, badge_text = get_data_freshness_badge(date_match.group(0))
        freshness_tag = f"  \n{badge_text}"

    if set_chg_pct <= -1.0:
        st.error(f"⚠️ **สภาวะตลาดรวม ({set_label}):** {set_val:,.2f} ({set_chg:+.2f} / {set_chg_pct:+.2f}%) — ตลาดลบหนัก! แนะนำลดขนาดไม้หรือถือเงินสด{freshness_tag}")
    elif set_chg_pct <= -0.3:
        st.warning(f"🟡 **สภาวะตลาดรวม ({set_label}):** {set_val:,.2f} ({set_chg:+.2f} / {set_chg_pct:+.2f}%) — ตลาดผันผวน คัดเฉพาะตัวเกรด A+ เท่านั้น{freshness_tag}")
    else:
        st.success(f"🟢 **สภาวะตลาดรวม ({set_label}):** {set_val:,.2f} ({set_chg:+.2f} / {set_chg_pct:+.2f}%) — ตลาดเอื้อต่อการเทรดเปิดโดด{freshness_tag}")
else:
    st.info("ℹ️ ไม่สามารถดึงข้อมูลดัชนีตลาดรวมได้ชั่วคราว (ยังกดสแกนหุ้นได้ตามปกติครับ)")

# --- แถบเมนู 5 แท็บ ---
TAB_OPTIONS = [
    "🔍 1. Gap-Up (1 วัน)",
    "📸 2. ยืนยันด้วยภาพ",
    "📈 3. เป้า 3 วัน",
    "🔥 4. VCP รอเบรก",
    "💎 5. ราคาที่แท้จริง"
]
active_tab = st.radio(
    "เลือกหน้าจอ",
    options=TAB_OPTIONS,
    label_visibility="collapsed"
)
st.write("")

# ==================== แท็บที่ 1: สแกนหุ้น ====================
if active_tab == TAB_OPTIONS[0]:
    if is_custom_mode:
        st.caption(f"✨ **โหมดดูหุ้นเอง:** {', '.join([s.replace('.BK','') for s in selected_universe])} (แสดงครบทุกตัว ไม่คัดทิ้ง)")
    else:
        st.caption(f"กลุ่ม: **{scan_group}** ({len(selected_universe)} ตัว) • เปลี่ยนได้ที่เมนูซ้าย (`>>`)")

    btn_label = "📊 ดูข้อมูลหุ้นที่เลือกทันที" if is_custom_mode else "🔍 สแกนหาหุ้น Top Picks ทันที"
    if st.button(btn_label, type="primary", use_container_width=True):
        if not selected_universe:
            st.warning("กรุณาพิมพ์ชื่อหุ้นอย่างน้อย 1 ตัวในช่อง Watchlist ด้านซ้ายครับ")
        else:
            progress = st.progress(0, text="กำลังดึงข้อมูลหุ้น...")
            results = []
            swing_results = []
            vcp_results = []

            cache_pkl = "data_cache/stocks_data.pkl"
            meta_path = "data_cache/meta.json"

            end_date = datetime.now() + timedelta(days=1)
            start_date = end_date - timedelta(days=180)
            data = yf.download(
                selected_universe,
                start=start_date.strftime("%Y-%m-%d"),
                end=end_date.strftime("%Y-%m-%d"),
                group_by="ticker",
                threads=True,
                progress=False
            )

            use_cache = False
            if (not is_custom_mode) and os.path.exists(cache_pkl):
                try:
                    cached_data = pd.read_pickle(cache_pkl)
                    if data is None or data.empty:
                        use_cache = True
                    else:
                        live_dates = data["PTT.BK"]["Close"].dropna().index if "PTT.BK" in data.columns.levels[0] else []
                        cache_dates = cached_data["PTT.BK"]["Close"].dropna().index if "PTT.BK" in cached_data.columns.levels[0] else []
                        if len(cache_dates) > 0 and (len(live_dates) == 0 or live_dates[-1] < cache_dates[-1]):
                            use_cache = True
                except Exception:
                    pass

            if use_cache:
                data = cached_data
                if os.path.exists(meta_path):
                    with open(meta_path, "r", encoding="utf-8") as f:
                        meta = json.load(f)
                    st.caption(f"📦 ใช้ข้อมูลแคชที่บันทึกไว้เมื่อ: **{meta.get('updated_at', '')}**")
            else:
                st.caption("🌐 ใช้ข้อมูลสดจาก Yahoo Finance")

            latest_data_date = ""
            for i, sym in enumerate(selected_universe):
                progress.progress((i + 1) / len(selected_universe), text=f"วิเคราะห์ {sym.replace('.BK', '')}")
                try:
                    if len(selected_universe) == 1:
                        df = yf.Ticker(sym).history(period="6mo")
                    else:
                        if sym not in data.columns.levels[0]:
                            continue
                        df = data[sym]

                    df = df.dropna()
                    if len(df) < 55: continue
                    if not latest_data_date:
                        latest_data_date = df.index[-1].strftime("%Y-%m-%d")

                    df = calculate_indicators(df)
                    t, p = df.iloc[-1], df.iloc[-2]
                    o, h, l, c, v = float(t['Open']), float(t['High']), float(t['Low']), float(t['Close']), float(t['Volume'])
                    prev_c = float(p['Close'])
                    chg_pct = ((c - prev_c) / prev_c) * 100
                    atr = float(t['ATR14']) if pd.notna(t['ATR14']) else 0.0
                    val_mb = (c * v) / 1_000_000
                    rng = h - l if h > l else 0.0001

                    avg_v = float(t['AvgVol10D']) if pd.notna(t['AvgVol10D']) else 0
                    avg_v3 = float(t['AvgVol3D']) if pd.notna(t['AvgVol3D']) else 0
                    rvol = v / avg_v if avg_v > 0 else 0
                    rsi = float(t['RSI14']) if pd.notna(t['RSI14']) else 50
                    r1, r2 = find_resistances(df, c)

                    if (is_custom_mode or (val_mb >= min_val and c > float(t['EMA20']) and rvol >= 1.2 and (50 <= rsi <= 72))):
                        if r1 and atr > 0:
                            r1_diff = r1 - c
                            upside_pct = (r1_diff / c) * 100
                            est_days = r1_diff / atr
                            if is_custom_mode or (upside_pct >= 4.0 and est_days <= 3.5):
                                plan_3d = calc_trade_plan(c, l, atr, tp1_setting, tp2_setting, sl_setting)
                                swing_results.append({
                                    "Symbol": sym.replace(".BK", ""),
                                    "Category": get_stock_category(sym, c, rvol, val_mb, chg_pct, h, l),
                                    "Price": c, "ChgPct": chg_pct, "RVOL": rvol,
                                    "R1": r1, "R2": r2,
                                    "UpsidePct": upside_pct, "R1Diff": r1_diff,
                                    "ATR": atr, "EstDays": est_days,
                                    "Plan": plan_3d,
                                    "Reasons": f"RSI {rsi:.0f} • RVOL {rvol:.1f}x • {'เหนือ' if c > float(t['EMA20']) else 'ใต้'} EMA20"
                                })

                    range_10d = (df['High'].tail(10).max() - df['Low'].tail(10).min()) / c
                    vol_3d = df['Volume'].tail(3).mean()
                    vol_20d = df['Volume'].tail(20).mean()
                    high60 = float(df['High'].tail(60).max())
                    ema50 = float(t['EMA50'])

                    is_uptrend = (c > ema50) and (c >= high60 * 0.85)
                    is_tight = range_10d <= 0.07
                    is_vol_dry = (vol_20d > 0) and (vol_3d < vol_20d * 0.75)
                    is_near_pivot = r1 and (((r1 - c) / c) <= 0.04)

                    if (is_custom_mode or (val_mb >= min_val and is_uptrend and is_tight and is_vol_dry and is_near_pivot)) and r1 and atr > 0:
                        sl_vcp = round_to_set_tick(float(df['Low'].tail(10).min()) - get_tick_size(c))
                        sell_r1 = round(r1 - get_tick_size(r1), 2)
                        r1_days = max(0.5, (sell_r1 - c) / atr)

                        sell_r2 = round(r2 - get_tick_size(r2), 2) if r2 else None
                        r2_days = max(1.0, (sell_r2 - c) / atr) if sell_r2 else None

                        target_for_rr = sell_r2 if sell_r2 else sell_r1
                        target_days = r2_days if r2_days is not None else r1_days
                        risk = c - sl_vcp
                        rr_vcp = ((target_for_rr - c) / risk) if risk > 0 else 0

                        if is_custom_mode or (rr_vcp >= vcp_min_rr and target_days <= vcp_max_days):
                            vcp_results.append({
                                "Symbol": sym.replace(".BK", ""),
                                "Category": get_stock_category(sym, c, rvol, val_mb, chg_pct, h, l),
                                "Price": c, "ChgPct": chg_pct,
                                "Range10D": range_10d * 100,
                                "VolRatio": (vol_3d / vol_20d) if vol_20d > 0 else 0,
                                "R1": r1,
                                "SellR1": sell_r1, "R1Pct": ((sell_r1 - c) / c) * 100, "R1Days": r1_days,
                                "SellR2": sell_r2, "R2Pct": ((sell_r2 - c) / c) * 100 if sell_r2 else 0, "R2Days": r2_days,
                                "TargetDays": target_days,
                                "SL": sl_vcp, "SLPct": ((sl_vcp - c) / c) * 100, "RR": rr_vcp
                            })

                    if not is_custom_mode:
                        if val_mb < min_val or h <= l or c <= o: continue
                        if chg_pct < min_chg_pct or chg_pct > max_chg_pct: continue

                    score = 0
                    reasons = [f"{chg_pct:+.2f}%"]

                    body_ratio = (c - o) / rng
                    if (c - l) / rng >= 0.85:
                        score += 20; reasons.append("ปิดจ่อ High")
                    if c > o and body_ratio >= 0.60:
                        reasons.append("แท่งแน่น")

                    if rvol >= 1.8:
                        score += 20; reasons.append(f"วอลุ่มพุ่ง {rvol:.1f}x")
                    elif rvol >= 1.3:
                        score += 10
                    if v > avg_v3 * 1.15 and avg_v3 > 0:
                        reasons.append("เงินสะสมเข้า")

                    high20 = float(t['High20D']) if pd.notna(t['High20D']) else h * 2
                    if c >= high20:
                        score += 20; reasons.append("เบรก 20 วัน")
                    elif c >= high20 * 0.98:
                        score += 10; reasons.append("จ่อเบรก")

                    if c > float(t['EMA20']) > float(t['EMA50']):
                        score += 15; reasons.append("เทรนด์ขาขึ้น")

                    if (h - c) / rng <= 0.15:
                        score += 10; reasons.append("ไส้บนสั้น")

                    if 55 <= rsi <= 73:
                        score += 10; reasons.append(f"RSI {rsi:.0f}")
                    if float(t['MACD']) > float(t['Signal']) and float(t['Hist']) > float(p['Hist']):
                        score += 5; reasons.append("MACD เร่ง")

                    if is_custom_mode or score >= min_score:
                        plan = calc_trade_plan(c, l, atr, tp1_setting, tp2_setting, sl_setting)
                        cat_badge = get_stock_category(sym, c, rvol, val_mb, chg_pct, h, l)
                        results.append({
                            "Symbol": sym.replace(".BK", ""),
                            "Category": cat_badge,
                            "Score": score, "Price": c, "ChgPct": chg_pct,
                            "RVOL": rvol, "ValueMB": val_mb, "ATR": atr,
                            "Reasons": " • ".join(reasons), "Plan": plan,
                            "R1": r1, "R2": r2
                        })
                except Exception:
                    continue

            progress.empty()
            st.session_state["latest_data_date"] = latest_data_date
            st.session_state["swing_results"] = sorted(swing_results, key=lambda x: (x["UpsidePct"], -x["EstDays"]), reverse=True)[:10]
            st.session_state["vcp_results"] = sorted(vcp_results, key=lambda x: (x["RR"], -x["Range10D"]), reverse=True)[:10]
            st.session_state["gapup_results"] = sorted(results, key=lambda x: (x["Score"], x["RVOL"]), reverse=True)[:max_picks]

    saved_date = st.session_state.get("latest_data_date", "")
    if saved_date:
        level, badge_text = get_data_freshness_badge(saved_date)
        if level == "success": st.success(badge_text)
        elif level == "warning": st.warning(badge_text)
        elif level == "error": st.error(badge_text)
        else: st.info(badge_text)

    gapup_data = st.session_state.get("gapup_results", None)
    if gapup_data is not None:
        if not gapup_data:
            st.warning(f"🛑 ไม่มีหุ้นผ่านเกณฑ์ {min_score} คะแนน (ช่วง +{min_chg_pct:.1f}% ถึง +{max_chg_pct:.1f}%)")
        else:
            for r in gapup_data:
                pl = r["Plan"]
                with st.container(border=True):
                    st.markdown(f"### {r['Symbol']} · {r['Category']}")
                    st.markdown(
                        f"**คะแนน:** `{r['Score']}/100` &nbsp;|&nbsp; "
                        f"**ราคาล่าสุด:** `{r['Price']:.2f} ฿ ({r['ChgPct']:+.2f}%)` &nbsp;|&nbsp; "
                        f"**RVOL:** `{r['RVOL']:.1f}x`"
                    )
                    st.caption(r['Reasons'])
                    st.markdown(
                        f"**📋 แผนขาย (Tick Size SET):**  \n"
                        f"🟢 **TP1:** `{pl['tp1']:.2f} ฿ ({pl['gain1_pct']:+.2f}%)` &nbsp;|&nbsp; "
                        f"🚀 **TP2:** `{pl['tp2']:.2f} ฿ ({pl['gain2_pct']:+.2f}%)`  \n"
                        f"🔴 **SL:** `{pl['sl']:.2f} ฿ ({pl['loss_pct']:+.2f}%)` &nbsp;|&nbsp; "
                        f"⚖️ **R:R:** {format_rr(pl['rr'])}"
                    )
                    if r["R1"]:
                        r1_diff = r["R1"] - r["Price"]
                        r1_pct = (r1_diff / r["Price"]) * 100
                        r1_days_str = f", คาด **~{r1_diff / r['ATR']:.1f} วัน**" if r["ATR"] > 0 else ""
                        sell_r1 = round(r["R1"] - get_tick_size(r["R1"]), 2)
                        sell_diff = sell_r1 - r["Price"]
                        sell_pct = (sell_diff / r["Price"]) * 100
                        r_text = (
                            f"🧱 **แนวต้านบนกราฟ:**  \n"
                            f"**R1 = {r['R1']:.2f} ฿** (ห่าง **+{r1_diff:.2f} ฿** / **+{r1_pct:.2f}%**{r1_days_str})  \n"
                            f"🎯 **แนะนำตั้งขาย (R1 - 1 ช่อง):** **`{sell_r1:.2f} ฿`** (กำไร **`{sell_diff:+.2f} ฿`** / **`{sell_pct:+.2f}%`**)"
                        )
                        if r["R2"]:
                            r2_diff = r["R2"] - r["Price"]
                            r2_pct = (r2_diff / r["Price"]) * 100
                            r2_days_str = f", คาด **~{r2_diff / r['ATR']:.1f} วัน**" if r["ATR"] > 0 else ""
                            sell_r2 = round(r["R2"] - get_tick_size(r["R2"]), 2)
                            sell_r2_pct = ((sell_r2 - r["Price"]) / r["Price"]) * 100
                            r_text += (
                                f"  \n**R2 = {r['R2']:.2f} ฿** (ห่าง **+{r2_diff:.2f} ฿** / **+{r2_pct:.2f}%**{r2_days_str})  \n"
                                f"🎯 **ขายดัก R2 (-1 ช่อง):** **`{sell_r2:.2f} ฿`** (กำไร **`{sell_r2_pct:+.2f}%`**)"
                            )
                        st.info(r_text)
                    else:
                        st.success("🚀 **Blue Sky:** เบรกสูงสุดในรอบ 6 เดือน ไม่มีแนวต้านเดิมขวางทาง!")

# ==================== แท็บที่ 2: ยืนยันจากรูป Streaming ====================
elif active_tab == TAB_OPTIONS[1]:
    st.subheader("📸 อัปโหลดภาพหน้าจอ Quote จากแอป Streaming")
    st.caption("กดอัปโหลดครั้งเดียว **เลือกได้หลายรูปพร้อมกัน (เช่น 2–3 รูป)** เพื่อวิเคราะห์และเทียบคะแนนทีเดียว")

    uploaded_files = st.file_uploader(
        "เลือกรูปแคปหน้าจอหุ้น (JPG/PNG — เลือกได้หลายไฟล์)",
        type=["jpg", "jpeg", "png"],
        accept_multiple_files=True
    )

    if uploaded_files:
        cols = st.columns(min(len(uploaded_files), 3))
        for idx, f in enumerate(uploaded_files):
            with cols[idx % 3]:
                st.image(Image.open(f), caption=f"รูปที่ {idx + 1}", use_container_width=True)

        if st.button(f"🤖 ให้ AI วิเคราะห์ทั้ง {len(uploaded_files)} รูปทีเดียว", type="primary", use_container_width=True):
            if not api_keys_list:
                st.error("⚠️ กรุณาใส่ Gemini API Key ในเมนูตั้งค่าด้านซ้ายก่อนนะครับ")
            else:
                batch_results = []
                progress = st.progress(0, text="กำลังเริ่มวิเคราะห์รูปภาพ...")
                for i, uploaded_file in enumerate(uploaded_files):
                    progress.progress((i + 1) / len(uploaded_files), text=f"กำลังวิเคราะห์รูปที่ {i + 1}/{len(uploaded_files)}...")
                    try:
                        img = Image.open(uploaded_file)
                        parsed, used_idx = extract_streaming_data(img, api_keys_list)
                        if not parsed or "symbol" not in parsed:
                            st.error(f"❌ รูปที่ {i + 1}: ไม่สามารถอ่านข้อมูลได้ กรุณาใช้ภาพแท็บ Quote แบบเต็มหน้า")
                            continue

                        sym = str(parsed["symbol"]).upper().strip()
                        price = float(parsed["price"])
                        high = float(parsed["high"])
                        low = float(parsed["low"])
                        avg_p = float(parsed["average"])
                        chg_pct = float(parsed.get("change_pct", 0.0))
                        vol = float(parsed["volume"])
                        val_mb = float(parsed["value_k"]) / 1000.0
                        total_bid = sum(float(x) for x in parsed.get("bid_volumes", []))
                        total_offer = sum(float(x) for x in parsed.get("offer_volumes", []))
                        bid_offer_ratio = (total_bid / total_offer) if total_offer > 0 else 1.0

                        df = yf.download(f"{sym}.BK", period="6mo", progress=False)
                        if isinstance(df.columns, pd.MultiIndex):
                            df.columns = df.columns.get_level_values(0)
                        df = calculate_indicators(df.dropna())
                        last_row = df.iloc[-1]
                        high20 = float(df['High'].tail(20).max())
                        avg_vol10 = float(df['Volume'].tail(10).mean())
                        ema20 = float(last_row['EMA20'])
                        ema50 = float(last_row['EMA50'])
                        atr = float(last_row['ATR14']) if pd.notna(last_row['ATR14']) else 0.0

                        plan = calc_trade_plan(price, low, atr, tp1_setting, tp2_setting, sl_setting)
                        r1, r2 = find_resistances(df, price)
                        rvol = vol / avg_vol10 if avg_vol10 > 0 else 0
                        cat_badge = get_stock_category(sym, price, rvol, val_mb, chg_pct, high, low)

                        score = 0
                        details = []
                        rng = high - low
                        close_pos = (price - low) / rng if rng > 0 else 0
                        if close_pos >= 0.85:
                            score += 20; details.append(("✅ ปิดใกล้จุดสูงสุดของวัน", f"โซน {close_pos*100:.0f}% ของแท่ง (+20)"))
                        elif close_pos >= 0.70:
                            score += 12; details.append(("🟡 ปิดค่อนข้างดี", f"โซน {close_pos*100:.0f}% ของแท่ง (+12)"))
                        else:
                            details.append(("❌ ปิดไม่สวย", f"โซน {close_pos*100:.0f}% ของแท่ง (+0)"))

                        if price > avg_p:
                            diff_avg = ((price - avg_p) / avg_p) * 100
                            score += 20; details.append(("✅ ยืนเหนือต้นทุนเฉลี่ยวันนี้ (Average)", f"{price:.2f} > {avg_p:.2f} (+{diff_avg:.2f}%) (+20)"))
                        else:
                            details.append(("❌ หลุดต้นทุนเฉลี่ยวันนี้", f"{price:.2f} < {avg_p:.2f} (+0)"))

                        if rvol >= 1.5:
                            score += 15; details.append(("✅ วอลุ่มเข้าจริง (Real-Time)", f"{rvol:.1f}x ของค่าเฉลี่ย 10 วัน (+15)"))
                        elif rvol >= 1.0:
                            score += 8; details.append(("🟡 วอลุ่มปกติ", f"{rvol:.1f}x ของค่าเฉลี่ย 10 วัน (+8)"))
                        else:
                            details.append(("❌ วอลุ่มบางกว่าปกติ", f"{rvol:.1f}x ของค่าเฉลี่ย 10 วัน (+0)"))

                        if 0.5 <= chg_pct <= 6.5:
                            score += 10; details.append(("✅ %Change อยู่ในโซนปลอดภัย", f"{chg_pct:+.2f}% (+10)"))
                        elif chg_pct > 6.5:
                            score += 3; details.append(("⚠️ บวกแรงไปแล้วในวันเดียว", f"{chg_pct:+.2f}% (+3)"))
                        else:
                            details.append(("🟡 ยังไม่ค่อยมีแรงส่ง", f"{chg_pct:+.2f}% (+0)"))

                        if price >= high20 * 0.99:
                            score += 15; details.append(("✅ เบรก/จ่อเบรก High 20 วัน", f"{price:.2f} vs แนวต้าน {high20:.2f} (+15)"))
                        else:
                            details.append(("🟡 ยังไม่ผ่านแนวต้าน 20 วัน", f"แนวต้าน {high20:.2f} (+0)"))

                        if price > ema20 > ema50:
                            score += 10; details.append(("✅ เทรนด์หลักเป็นขาขึ้น", f"EMA20={ema20:.2f} > EMA50={ema50:.2f} (+10)"))
                        elif price > ema20:
                            score += 6; details.append(("🟡 ยืนเหนือ EMA20 ได้", f"EMA20={ema20:.2f} (+6)"))
                        else:
                            details.append(("❌ อยู่ใต้ EMA20", f"EMA20={ema20:.2f} (+0)"))

                        red_flags = []
                        if bid_offer_ratio >= 1.1:
                            score += 10; details.append(("✅ ฝั่ง Bid หนุนดี", f"Bid/Offer = {bid_offer_ratio:.2f}x (+10)"))
                        elif bid_offer_ratio >= 0.7:
                            score += 6; details.append(("🟡 Bid/Offer สูสีกัน", f"Bid/Offer = {bid_offer_ratio:.2f}x (+6)"))
                        elif bid_offer_ratio >= 0.3:
                            score += 2; details.append(("⚠️ Offer ค่อนข้างหนา", f"Bid/Offer = {bid_offer_ratio:.2f}x (+2)"))
                        else:
                            details.append(("🔴 Offer หนาผิดปกติ", f"Bid/Offer = {bid_offer_ratio:.2f}x (+0)"))
                            red_flags.append(f"**Offer หนาเกินไป ({bid_offer_ratio:.2f}x):** ฝั่งขายกดหนากว่าฝั่งซื้อมาก")

                        if plan['rr'] < 1.0:
                            red_flags.append(f"**R:R ต่ำกว่า 1 ({plan['rr']:.2f}):** เป้า TP1 เสี่ยงมากกว่ากำไร")

                        if red_flags and score >= 70:
                            verdict = "⚠️ ระวัง! ทรงสวยแต่ติดธงแดง (ควรรอจังหวะ/ลดขนาดไม้)"
                        elif score >= 80:
                            verdict = "🔥 น่าซื้อ ATC (โอกาสเปิดโดดสูง)"
                        elif score >= 65:
                            verdict = "🟡 กลางๆ / แบ่งไม้เล็กหรือรอยืนยัน"
                        else:
                            verdict = "🛑 ไม่ควรห่อข้าม (ความเสี่ยงสูง)"

                        batch_results.append({
                            "sym": sym, "cat_badge": cat_badge, "score": score,
                            "used_idx": used_idx, "verdict": verdict, "red_flags": red_flags,
                            "price": price, "chg_pct": chg_pct, "val_mb": val_mb,
                            "total_bid": total_bid, "total_offer": total_offer,
                            "plan": plan, "r1": r1, "r2": r2, "atr": atr, "details": details
                        })
                    except Exception as e:
                        st.error(f"❌ รูปที่ {i + 1} เกิดข้อผิดพลาด: {e}")

                progress.empty()
                batch_results.sort(key=lambda x: (len(x["red_flags"]) == 0, x["score"]), reverse=True)
                st.session_state["tab2_results"] = batch_results

    saved_tab2 = st.session_state.get("tab2_results", None)
    if saved_tab2:
        for res in saved_tab2:
            st.divider()
            st.subheader(f"ผลยืนยันหุ้น: {res['sym']} ({res['cat_badge']}) — {res['score']}/100 คะแนน")
            st.caption(f"✅ วิเคราะห์สำเร็จด้วย API Key ลำดับที่ {res['used_idx']}")
            if res["red_flags"]:
                st.error("🚨 **สัญญาณเตือนก่อนตัดสินใจ:**  \n" + "  \n".join([f"• {flag}" for flag in res["red_flags"]]))
            st.info(f"**คำแนะนำ:** {res['verdict']}")
            pl = res["plan"]
            with st.container(border=True):
                st.markdown(
                    f"### 🎯 แผนขาย **{res['sym']}** (เข้า `{res['price']:.2f} ฿` / `{res['chg_pct']:+.2f}%`)  \n"
                    f"🟢 **TP1:** `{pl['tp1']:.2f} ฿ ({pl['gain1_pct']:+.2f}%)` &nbsp;|&nbsp; "
                    f"🚀 **TP2:** `{pl['tp2']:.2f} ฿ ({pl['gain2_pct']:+.2f}%)`  \n"
                    f"🔴 **SL:** `{pl['sl']:.2f} ฿ ({pl['loss_pct']:+.2f}%)` &nbsp;|&nbsp; "
                    f"⚖️ **R:R:** {format_rr(pl['rr'])}"
                )
                if res["r1"]:
                    r1_diff = res["r1"] - res["price"]
                    r1_pct = (r1_diff / res["price"]) * 100
                    r1_days_str = f", คาด **~{r1_diff / res['atr']:.1f} วัน**" if res["atr"] > 0 else ""
                    sell_r1 = round(res["r1"] - get_tick_size(res["r1"]), 2)
                    sell_diff = sell_r1 - res["price"]
                    sell_pct = (sell_diff / res["price"]) * 100
                    r_text = (
                        f"🧱 **แนวต้านบนกราฟ:**  \n"
                        f"**R1 = {res['r1']:.2f} ฿** (ห่าง **+{r1_diff:.2f} ฿** / **+{r1_pct:.2f}%**{r1_days_str})  \n"
                        f"🎯 **แนะนำตั้งขาย (R1 - 1 ช่อง):** **`{sell_r1:.2f} ฿`** (กำไร **`{sell_diff:+.2f} ฿`** / **`{sell_pct:+.2f}%`**)"
                    )
                    if res["r2"]:
                        r2_diff = res["r2"] - res["price"]
                        r2_pct = (r2_diff / res["price"]) * 100
                        r2_days_str = f", คาด **~{r2_diff / res['atr']:.1f} วัน**" if res["atr"] > 0 else ""
                        sell_r2 = round(res["r2"] - get_tick_size(res["r2"]), 2)
                        sell_r2_pct = ((sell_r2 - res["price"]) / res["price"]) * 100
                        r_text += (
                            f"  \n**R2 = {res['r2']:.2f} ฿** (ห่าง **+{r2_diff:.2f} ฿** / **+{r2_pct:.2f}%**{r2_days_str})  \n"
                            f"🎯 **ขายดัก R2 (-1 ช่อง):** **`{sell_r2:.2f} ฿`** (กำไร **`{sell_r2_pct:+.2f}%`**)"
                        )
                    st.info(r_text)
                else:
                    st.success("🚀 **Blue Sky:** เบรกสูงสุดในรอบ 6 เดือน ไม่มีแนวต้านเดิมขวางทาง!")
            st.markdown(
                f"**ราคา:** `{res['price']:.2f} ฿ ({res['chg_pct']:+.2f}%)` &nbsp;|&nbsp; "
                f"**มูลค่า:** `{res['val_mb']:.1f} ลบ.`  \n"
                f"**Bid 5 ช่อง:** `{res['total_bid']:,.0f}` &nbsp;|&nbsp; "
                f"**Offer 5 ช่อง:** `{res['total_offer']:,.0f}`"
            )
            with st.expander(f"ดูรายละเอียดการตรวจสอบทีละข้อ ({res['sym']})"):
                for title, desc in res["details"]:
                    st.write(f"- {title} : {desc}")

# ==================== แท็บที่ 3: อัพไซด์สูง เป้า 3 วัน ====================
elif active_tab == TAB_OPTIONS[2]:
    st.subheader("📈 หุ้นอัพไซด์สูง (เป้า ~3 วัน)")
    st.caption("คัดอัตโนมัติจากการกดสแกนในแท็บที่ 1 โดยใช้ค่า **ATR14** คำนวณโอกาสวิ่งถึงแนวต้าน R1 ภายใน ~3 วัน")
    swing_data = st.session_state.get("swing_results", None)
    if swing_data is None:
        st.info("ℹ️ กรุณากดปุ่ม **สแกนหาหุ้น Top Picks ทันที** ในแท็บที่ 1 ก่อนครับ")
    elif not swing_data:
        st.warning("🛑 รอบสแกนล่าสุดยังไม่พบหุ้นที่อัพไซด์ถึง R1 ≥ 4% และมีโอกาสวิ่งถึงภายใน 3.5 วันครับ")
    else:
        for r in swing_data:
            pl = r["Plan"]
            sell_r1 = round(r["R1"] - get_tick_size(r["R1"]), 2)
            sell_diff = sell_r1 - r["Price"]
            sell_pct = (sell_diff / r["Price"]) * 100
            with st.container(border=True):
                st.markdown(f"### {r['Symbol']} · {r['Category']}")
                st.markdown(f"**ราคา:** `{r['Price']:.2f} ฿ ({r['ChgPct']:+.2f}%)` &nbsp;|&nbsp; **R1:** `{r['R1']:.2f} ฿` (อัพไซด์ **+{r['R1Diff']:.2f} ฿ / +{r['UpsidePct']:.2f}%**)")
                st.markdown(f"🎯 **แนะนำตั้งขาย (R1 - 1 ช่อง):** **`{sell_r1:.2f} ฿`** (กำไร **`{sell_diff:+.2f} ฿`** / **`{sell_pct:+.2f}%`**)")
                st.markdown(f"**ระยะวิ่งเฉลี่ย (ATR):** `{r['ATR']:.2f} ฿/วัน` &nbsp;|&nbsp; **คาดว่าจะถึง R1 ใน:** `~{r['EstDays']:.1f} วัน`")
                st.caption(f"{r['Reasons']} • **จุดคัด SL แนะนำ:** `{pl['sl']:.2f} ฿ ({pl['loss_pct']:+.2f}%)`")

# ==================== แท็บที่ 4: หุ้น VCP ฟอร์มตัวรอเบรก ====================
elif active_tab == TAB_OPTIONS[3]:
    st.subheader("🔥 หุ้น VCP ฟอร์มตัวรอเบรกขึ้นแรง")
    st.caption(f"คัดเฉพาะ **กรอบ 10 วันแคบ ≤ 7%** • **วอลุ่มแห้ง < 75%** • **จ่อ R1 ≤ 4%** • **R:R ≥ {vcp_min_rr:.1f}** • **ถึงเป้า ≤ {vcp_max_days} วัน**")
    vcp_data = st.session_state.get("vcp_results", None)
    if vcp_data is None:
        st.info("ℹ️ กรุณากดปุ่ม **สแกนหาหุ้น Top Picks ทันที** ในแท็บที่ 1 ก่อนครับ")
    elif not vcp_data:
        st.warning(f"🛑 รอบสแกนล่าสุดยังไม่พบหุ้น VCP ที่ผ่านเกณฑ์ (R:R ≥ {vcp_min_rr:.1f} และถึงเป้าใน ≤ {vcp_max_days} วัน) ครับ")
    else:
        for r in vcp_data:
            max_hold_after_break = min(7, int(round(r["TargetDays"])) + 2)
            r1_val = r.get("R1", r["SellR1"])
            with st.container(border=True):
                st.markdown(f"### {r['Symbol']} · {r['Category']}")
                st.markdown(f"**ราคา:** `{r['Price']:.2f} ฿ ({r['ChgPct']:+.2f}%)` &nbsp;|&nbsp; **กรอบ 10 วัน:** `แคบ {r['Range10D']:.1f}%` &nbsp;|&nbsp; **วอลุ่ม:** `{r['VolRatio']:.2f}x`")
                target_lines = ""
                if r["R1Pct"] > 0:
                    target_lines += f"🎯 **ขายสั้น (R1 - 1 ช่อง):** **`{r['SellR1']:.2f} ฿ ({r['R1Pct']:+.2f}%)`** · คาด **~{r['R1Days']:.1f} วัน**"
                if r["SellR2"]:
                    prefix = "  \n" if target_lines else ""
                    target_lines += f"{prefix}🚀 **ขายหลัก (R2 - 1 ช่อง):** **`{r['SellR2']:.2f} ฿ ({r['R2Pct']:+.2f}%)`** · คาด **~{r['R2Days']:.1f} วัน**"
                st.markdown(target_lines)
                st.markdown(f"🔴 **SL (หลุดฐาน 10 วัน):** `{r['SL']:.2f} ฿ ({r['SLPct']:+.2f}%)` &nbsp;|&nbsp; ⚖️ **R:R:** {format_rr(r['RR'])}")
                st.info(
                    f"⏱️ **แผนเวลาถือ (Time Stop):** รอเบรก **R1 ({r1_val:.2f} ฿)** ไม่เกิน **5–7 วันทำการ**  \n"
                    f"หากเบรกแล้วถือลุ้นเป้าหลักไม่เกิน **{max_hold_after_break} วัน** (ถ้านิ่งหรือหลุดกลับใต้ **`{r1_val:.2f} ฿`** ให้คัดออก)"
                )
# ==================== แท็บที่ 5: Deep Value Scanner (ครบทุกมิติ + AI วิเคราะห์รายตัว) ====================
elif active_tab == TAB_OPTIONS[4]:
    st.subheader("💎 หามูลค่าที่แท้จริง (Deep Analysis + AI รายตัว)")
    st.caption("ช้าแต่ชัวร์: ตรวจครบทั้ง **มูลค่า (Growth/Dividend) • ปันผล • สภาพคล่อง • กราฟ EMA50/RSI • และ AI สรุปรายตัว**")

    val_scan_mode = st.radio(
        "โหมดการค้นหา",
        options=[
            f"🤖 สแกนหาหุ้นถูกอัตโนมัติ ({scan_group})",
            "✍️ พิมพ์ชื่อหุ้นเอง"
        ],
        index=0,
        horizontal=True
    )
    is_auto_val = val_scan_mode.startswith("🤖")

    if is_auto_val:
        col_f1, col_f2 = st.columns(2)
        with col_f1:
            top_n_val = st.selectbox("แสดงสูงสุด (ตัว)", [5, 10, 15, 20], index=1)
        with col_f2:
            buffett_strict = st.checkbox("🏆 คัดเฉพาะหุ้นคุณภาพ (FCF > 0)", value=True)
        col_f3, col_f4 = st.columns(2)
        with col_f3:
            style_filter = st.selectbox(
                "กรองสไตล์หุ้น",
                ["ทั้งหมด (ผสม)", "💰 เน้นหุ้นปันผล (Yield ≥ 5%)", "🚀 เน้นหุ้นเติบโต (Growth)"],
                index=0
            )
        with col_f4:
            hide_illiquid = st.checkbox("💧 ซ่อนหุ้นสภาพคล่องต่ำ (< 2 ลบ./วัน)", value=False)
        st.caption("เกณฑ์ Auto MOS ตามกลุ่ม: พลังงาน `≥ 20%` • ธนาคาร/อสังหาฯ `≥ 15%` • ทั่วไป/ค้าปลีก `≥ 12%` • การแพทย์/เทคฯ/โรงไฟฟ้า `≥ 10%`")
    else:
        val_symbols_raw = st.text_input(
            "พิมพ์ชื่อหุ้นที่ต้องการวิเคราะห์เจาะลึก (คั่นด้วยลูกน้ำ ,)",
            value="",
            placeholder="เช่น SPVI, AP, SPALI, BBL, TNP"
        )
        top_n_val = 99
        buffett_strict = False
        style_filter = "ทั้งหมด (ผสม)"
        hide_illiquid = False

    def ask_ai_deep_dive(stock_data: dict, api_keys: list) -> str:
        prompt = f"""
คุณเป็นนักวิเคราะห์หุ้นไทยมืออาชีพ ช่วยวิเคราะห์หุ้น {stock_data['Symbol']} ({stock_data.get('Name','')}) แบบกระชับ ตรงไปตรงมา เป็นภาษาไทย 3 หัวข้อ:
1. **จุดเด่นที่น่าสนใจ** (อิงจากข้อมูลด้านล่าง)
2. **จุดเสี่ยง / กับดักที่ต้องระวัง** (เช่น สภาพคล่อง, เทรนด์ขาลง, P/E ผิดปกติ, วัฏจักรธุรกิจ)
3. **คำแนะนำกลยุทธ์** (ควรทยอยสะสม, รอเบรกแนวต้าน, หรือหลีกเลี่ยง)

ข้อมูลล่าสุด:
- กลุ่มธุรกิจ: {stock_data['SectorLabel']} | สไตล์: {stock_data['StockStyle']}
- ราคาตลาด: {stock_data['Price']:.2f} บาท | มูลค่าที่แท้จริง (ระบบประเมิน): {stock_data['FairValue']:.2f} บาท (ส่วนลด {stock_data['MOS']:+.1f}%)
- P/E: {stock_data['PE']} | P/BV: {stock_data['PBV']} | ROE: {stock_data['ROE']}
- เงินปันผล: {stock_data.get('DivRate')} บาท/หุ้น ({stock_data.get('DivYield')}%)
- สภาพคล่องเฉลี่ย 20 วัน: {stock_data.get('AvgValMB', 0):.2f} ล้านบาท/วัน
- เทคนิค: EMA50 = {stock_data.get('EMA50')} | RSI14 = {stock_data.get('RSI14')} ({stock_data.get('TechStatus','')})
- ผลตรวจคุณภาพ: {stock_data['TrapSummary']}
"""
        for key in api_keys:
            try:
                genai.configure(api_key=key.strip())
                model = genai.GenerativeModel("gemini-3.5-flash-lite")
                resp = model.generate_content(prompt)
                if resp and resp.text:
                    return resp.text.strip()
            except Exception:
                continue
        return "⚠️ ไม่สามารถเรียก AI ได้ในขณะนี้ กรุณาตรวจสอบ Gemini API Key ในเมนูด้านซ้าย"

    def run_intrinsic_scan(symbols_list, is_auto, strict_fcf, filter_style, drop_illiquid):
        val_results = []
        ok_count = 0
        fv_count = 0
        fb_count = 0
        fail_count = 0
        last_err = ""
        progress = st.progress(0, text="กำลังวิเคราะห์เจาะลึกทีละตัว (งบ + ปันผล + สภาพคล่อง + กราฟ)...")
        for i, sym in enumerate(symbols_list):
            progress.progress((i + 1) / len(symbols_list), text=f"เจาะลึก {sym} ({i + 1}/{len(symbols_list)})...")
            try:
                if i > 0:
                    time.sleep(0.15)
                d = fetch_fundamentals_with_fallback(sym)
                if not d:
                    fail_count += 1
                    continue

                ok_count += 1
                if d["used_fallback"]:
                    fb_count += 1

                # --- ดึงกราฟเทคนิค & สภาพคล่อง (ช้าแต่ชัวร์เหมือนเปิดกราฟดูเอง) ---
                avg_val_mb = 0.0
                ema50_val = None
                rsi14_val = None
                tech_status = "ไม่ทราบ"
                is_below_ema50 = False
                try:
                    hist_df = yf.Ticker(f"{sym}.BK").history(period="6mo")
                    if hist_df is not None and not hist_df.empty and len(hist_df) >= 20:
                        hist_df = calculate_indicators(hist_df.dropna())
                        last_h = hist_df.iloc[-1]
                        val_series = hist_df['Close'] * hist_df['Volume']
                        avg_val_mb = float(val_series.tail(20).mean()) / 1_000_000.0
                        if pd.notna(last_h['EMA50']):
                            ema50_val = float(last_h['EMA50'])
                            is_below_ema50 = (d["price"] < ema50_val)
                        if pd.notna(last_h['RSI14']):
                            rsi14_val = float(last_h['RSI14'])
                        if ema50_val is not None:
                            tech_status = "ใต้ EMA50 (ขาลง/พักตัว)" if is_below_ema50 else "เหนือ EMA50 (ขาขึ้น)"
                except Exception:
                    pass

                if is_auto and drop_illiquid and avg_val_mb < 2.0:
                    continue

                price = d["price"]
                auto_pe, auto_mos, sector_label = get_auto_pe_and_mos(d["sector"], sym)
                eps, fwd_eps, bvps = d["eps"], d["fwd_eps"], d["bvps"]
                pe, pbv = d["pe"], d["pbv"]
                div_yield = d["div_yield"]
                div_rate = d.get("div_rate")
                analyst_target = d["analyst_target"]
                fcf = d["fcf"]
                roe = d["roe"]
                rev_growth, earn_growth = d["rev_growth"], d["earn_growth"]
                de_ratio, op_cf = d["de_ratio"], d["op_cf"]

                fixed_div = (div_yield * 100 if div_yield < 1 else div_yield) if div_yield else None

                # --- จำแนกสไตล์หุ้นอัตโนมัติ ---
                is_div_stock = (fixed_div is not None and fixed_div >= 5.0)
                is_growth_stock = (
                    (not is_div_stock) and
                    (
                        (roe is not None and roe >= 0.15) or
                        (earn_growth is not None and earn_growth >= 0.10) or
                        (rev_growth is not None and rev_growth >= 0.10)
                    )
                )
                if is_div_stock:
                    stock_style = "💰 สายปันผล"
                elif is_growth_stock:
                    stock_style = "🚀 สายเติบโต"
                else:
                    stock_style = "⚖️ สายผสม"

                if is_auto:
                    if filter_style.startswith("💰") and not is_div_stock:
                        continue
                    if filter_style.startswith("🚀") and not is_growth_stock:
                        continue

                # 1. Target Yield Valuation
                target_yield_pct = 6.0 if sector_label in ["การเงิน/ธนาคาร", "สาธารณูปโภค/โรงไฟฟ้า"] else 6.5
                ddm_val = float(div_rate / (target_yield_pct / 100.0)) if (is_div_stock and div_rate and div_rate > 0) else None

                # 2. DCF เงินสดจริง
                dcf_val = d["dcf_val"]
                if sector_label == "การเงิน/ธนาคาร":
                    dcf_val = None
                elif dcf_val is not None and dcf_val > price * 3.0:
                    dcf_val = None

                # 3. Graham Number
                graham = None
                if sector_label not in ["การเงิน/ธนาคาร", "พลังงาน/โภคภัณฑ์", "อสังหาฯ"]:
                    if eps and bvps and eps > 0 and bvps > 0:
                        graham = float(np.sqrt(22.5 * eps * bvps))

                # 4. Auto P/E
                pe_val = None
                eps_valid_fwd = False
                if fwd_eps and fwd_eps > 0:
                    if not (eps and eps > 0) or (fwd_eps <= eps * 3.0):
                        eps_valid_fwd = True
                used_eps = fwd_eps if eps_valid_fwd else (eps if (eps and eps > 0) else None)
                if used_eps:
                    pe_val = float(used_eps * auto_pe)

                is_abnormal_pe = (pe is not None and 0 < pe < 4.0)
                if is_abnormal_pe and analyst_target and analyst_target > 0:
                    fair_value = float(analyst_target)
                    fv_note = "ยึดเป้าโบรคฯ เป็นหลัก (P/E ต่ำผิดปกติ)"
                elif is_div_stock:
                    candidates = [v for v in [ddm_val, pe_val, analyst_target] if v is not None and v > 0]
                    fair_value = float(np.mean(candidates)) if candidates else None
                    fv_note = f"สูตรสายปันผล (Target Yield {target_yield_pct:.1f}%)"
                elif is_growth_stock:
                    candidates = [v for v in [pe_val, dcf_val, analyst_target] if v is not None and v > 0]
                    fair_value = float(np.mean(candidates)) if candidates else None
                    fv_note = "สูตรสายเติบโต (P/E + DCF + เป้าโบรคฯ)"
                else:
                    candidates = [v for v in [pe_val, dcf_val, graham, analyst_target] if v is not None and v > 0]
                    fair_value = float(np.mean(candidates)) if candidates else None
                    fv_note = "คำนวณจากงบการเงินสำรอง" if d["used_fallback"] else ""

                if fair_value is not None:
                    fv_count += 1

                mos_pct = ((fair_value - price) / price) * 100 if fair_value else None

                if is_auto:
                    if mos_pct is None or mos_pct < auto_mos:
                        continue
                    if strict_fcf and fcf is not None and fcf <= 0:
                        continue

                # --- ตรวจคุณภาพ 6 ข้อ ---
                trap_reasons = []
                missing_fields = []
                checked_count = 0

                if rev_growth is not None:
                    checked_count += 1
                    if rev_growth < 0: trap_reasons.append(f"รายได้หดตัว ({rev_growth*100:.1f}%)")
                else: missing_fields.append("รายได้")

                if earn_growth is not None:
                    checked_count += 1
                    if earn_growth < 0: trap_reasons.append(f"กำไรหดตัว ({earn_growth*100:.1f}%)")
                else: missing_fields.append("กำไร")

                if de_ratio is not None:
                    checked_count += 1
                    if de_ratio > 150: trap_reasons.append(f"หนี้สูง (D/E {de_ratio/100:.2f}x)")
                else: missing_fields.append("D/E")

                if op_cf is not None:
                    checked_count += 1
                    if op_cf < 0: trap_reasons.append("กระแสเงินสดดำเนินงานติดลบ")
                else: missing_fields.append("กระแสเงินสด")

                if fcf is not None:
                    checked_count += 1
                    if fcf < 0: trap_reasons.append("FCF ติดลบ")
                else: missing_fields.append("FCF")

                if roe is not None:
                    checked_count += 1
                    if roe < 0.08: trap_reasons.append(f"ROE ต่ำ ({roe*100:.1f}%)")
                else: missing_fields.append("ROE")

                if is_abnormal_pe:
                    trap_reasons.append(f"P/E ต่ำผิดปกติ ({pe:.1f}x) ระวังกำไรพิเศษ")

                is_buffett_moat = (
                    (roe is not None and roe >= 0.15) and
                    (fcf is not None and fcf > 0) and
                    len(trap_reasons) == 0
                )

                missing_note = f"  \nℹ️ *ไม่มีข้อมูลตรวจ: {', '.join(missing_fields)}*" if missing_fields else ""

                if checked_count == 0:
                    trap_level = "warning"
                    trap_summary = "⚠️ **ไม่สามารถตรวจสุขภาพธุรกิจได้**"
                elif len(trap_reasons) >= 2:
                    trap_level = "error"
                    trap_summary = f"🔴 **เสี่ยงกับดักหุ้นถูก:** {', '.join(trap_reasons)}{missing_note}"
                elif len(trap_reasons) == 1:
                    trap_level = "warning"
                    trap_summary = f"🟡 **เฝ้าระวัง ({len(trap_reasons)}/{checked_count} ข้อ):** {trap_reasons[0]}{missing_note}"
                else:
                    if is_buffett_moat:
                        trap_level = "success"
                        trap_summary = f"🏆 **เข้าตำราบัฟเฟตต์ (ROE {roe*100:.1f}% • FCF บวก)**{missing_note}"
                    elif missing_fields:
                        trap_level = "warning"
                        trap_summary = f"🟡 **ไม่พบสัญญาณถดถอย (ตรวจได้ {checked_count}/6 ข้อ)**{missing_note}"
                    else:
                        trap_level = "success"
                        trap_summary = "🟢 **พื้นฐานแข็งแกร่ง:** ตรวจผ่านครบ 6/6 ข้อ"

                val_results.append({
                    "Symbol": sym, "Name": d.get("name", ""),
                    "SectorLabel": sector_label, "StockStyle": stock_style,
                    "AutoPE": auto_pe, "AutoMOS": auto_mos,
                    "Price": price, "FairValue": fair_value, "FVNote": fv_note,
                    "MOS": mos_pct, "DDMVal": ddm_val, "TargetYield": target_yield_pct,
                    "Graham": graham, "PEVal": pe_val,
                    "DCFVal": dcf_val, "Analyst": analyst_target,
                    "PE": pe, "PBV": pbv, "ROE": roe,
                    "DivRate": div_rate, "DivYield": fixed_div,
                    "AvgValMB": avg_val_mb, "EMA50": ema50_val, "RSI14": rsi14_val,
                    "TechStatus": tech_status, "IsBelowEMA50": is_below_ema50,
                    "IsDivStock": is_div_stock, "IsBuffettMoat": is_buffett_moat,
                    "TrapLevel": trap_level, "TrapSummary": trap_summary
                })
            except Exception as e:
                fail_count += 1
                last_err = str(e)
                continue

        progress.empty()
        val_results.sort(
            key=lambda x: (
                x["TrapLevel"] != "error",
                x["IsBuffettMoat"],
                not x["IsBelowEMA50"],
                x["MOS"] if x["MOS"] is not None else -999
            ),
            reverse=True
        )
        return val_results, ok_count, fv_count, fb_count, fail_count, last_err

    btn_val_label = "🔄 สแกนเจาะลึกทุกมิติ (ช้าแต่ชัวร์)" if is_auto_val else "💎 วิเคราะห์เจาะลึกทันที"
    manual_trigger = st.button(btn_val_label, type="primary", use_container_width=True)

    auto_key = f"{scan_group}_{buffett_strict}_{style_filter}_{hide_illiquid}_deep_v9"
    need_auto_run = is_auto_val and (st.session_state.get("tab5_auto_key") != auto_key)

    if manual_trigger or need_auto_run:
        if is_auto_val:
            symbols = [s.replace(".BK", "") for s in selected_universe]
            if symbols:
                res, ok_c, fv_c, fb_c, fail_c, err_msg = run_intrinsic_scan(symbols, True, buffett_strict, style_filter, hide_illiquid)
                st.session_state["tab5_results"] = res[:top_n_val]
                st.session_state["tab5_stats"] = (ok_c, fv_c, fb_c, fail_c, err_msg)
                st.session_state["tab5_auto_key"] = auto_key
        else:
            symbols = [s.strip().upper() for s in val_symbols_raw.split(",") if s.strip()]
            if not symbols:
                st.warning("กรุณาพิมพ์ชื่อหุ้นอย่างน้อย 1 ตัวครับ")
            else:
                res, ok_c, fv_c, fb_c, fail_c, err_msg = run_intrinsic_scan(symbols, False, False, "ทั้งหมด (ผสม)", False)
                st.session_state["tab5_results"] = res
                st.session_state["tab5_stats"] = (ok_c, fv_c, fb_c, fail_c, err_msg)

    stats = st.session_state.get("tab5_stats")
    if stats:
        ok_c, fv_c, fb_c, fail_c, err_msg = stats
        if ok_c == 0 and fail_c > 0:
            st.error(f"🚨 **Yahoo Finance ไม่ส่งข้อมูลกลับมา (ล้มเหลว {fail_c} ตัว)** — `*รายละเอียด:* {err_msg}`")
        else:
            fb_txt = f" • ใช้ข้อมูลสำรอง **{fb_c}** ตัว" if fb_c > 0 else ""
            st.caption(f"ℹ️ วิเคราะห์ได้ **{ok_c}** ตัว • คำนวณมูลค่าได้จริง **{fv_c}** ตัว{fb_txt} • ข้าม **{fail_c}** ตัว")

    saved_tab5 = st.session_state.get("tab5_results", None)
    if saved_tab5 is not None:
        if not saved_tab5:
            st.warning("🛑 ยังไม่พบหุ้นที่ผ่านเกณฑ์ในรอบสแกนนี้ครับ")
        else:
            st.caption(f"พบหุ้นที่น่าสนใจ **{len(saved_tab5)}** ตัว (เรียง: คุณภาพดี → เหนือ EMA50 → ส่วนลดสูงสุด)")
            for r in saved_tab5:
                with st.container(border=True):
                    moat_badge = " 🏆" if r.get("IsBuffettMoat") else ""
                    st.markdown(f"### {r['Symbol']}{moat_badge} · {r['StockStyle']} · {r['SectorLabel']} — `{r['Price']:.2f} ฿`")
                    if r.get("Name"):
                        st.caption(f"🏢 **{r['Name']}**")

                    if r["FairValue"] is not None and r["MOS"] is not None:
                        if r["MOS"] >= r["AutoMOS"]:
                            status_badge = f":green[**🟢 ถูกกว่ามูลค่า: {r['MOS']:+.1f}%** (เกณฑ์ ≥{r['AutoMOS']}%)]"
                        elif r["MOS"] >= -10:
                            status_badge = f":orange[**🟡 ราคาเหมาะสม: {r['MOS']:+.1f}%** (เกณฑ์ ≥{r['AutoMOS']}%)]"
                        else:
                            status_badge = f":red[**🔴 แพงกว่ามูลค่า: {r['MOS']:+.1f}%**]"
                        fv_extra = f" *({r['FVNote']})*" if r.get("FVNote") else ""
                        st.markdown(f"**มูลค่าที่แท้จริง:** **`{r['FairValue']:.2f} ฿`**{fv_extra} &nbsp;|&nbsp; {status_badge}")

                    # --- แสดงสภาพคล่อง & เทรนด์กราฟ (กันมีดหล่น / หุ้นบาง) ---
                    liq_val = r.get("AvgValMB", 0)
                    liq_badge = f"⚠️ สภาพคล่องต่ำ (`{liq_val:.2f} ลบ./วัน`)" if liq_val < 5.0 else f"💧 สภาพคล่องดี (`{liq_val:.1f} ลบ./วัน`)"
                    ema_str = f"`{r['EMA50']:.2f} ฿`" if r.get("EMA50") else "-"
                    rsi_str = f"`{r['RSI14']:.1f}`" if r.get("RSI14") else "-"
                    if r.get("IsBelowEMA50"):
                        st.warning(f"📉 **กราฟยังขาลง (ระวังมีดหล่น):** ราคาใต้ EMA50 ({ema_str}) • RSI {rsi_str} &nbsp;|&nbsp; {liq_badge}")
                    else:
                        st.success(f"📈 **กราฟยืนยันขาขึ้น:** ราคาเหนือ EMA50 ({ema_str}) • RSI {rsi_str} &nbsp;|&nbsp; {liq_badge}")

                    if r.get("DivYield") is not None:
                        div_baht = f"{r['DivRate']:.2f} ฿/หุ้น" if r.get("DivRate") else "-"
                        div_verdict = "🟢 ปันผลสูงคุ้มถือ" if r["DivYield"] >= 5.0 else "ปันผลปกติ"
                        st.info(f"💰 **เงินปันผลต่อปี:** **`{div_baht}`** (**`{r['DivYield']:.2f}%`**) — {div_verdict}")

                    if r.get("TrapLevel") == "error":
                        st.error(r["TrapSummary"])
                    elif r.get("TrapLevel") == "warning":
                        st.warning(r["TrapSummary"])
                    elif r.get("TrapLevel") == "success":
                        st.success(r["TrapSummary"])

                    col1, col2, col3, col4 = st.columns(4)
                    if r.get("IsDivStock"):
                        col1.metric(f"Target Yield {r['TargetYield']:.1f}%", f"{r['DDMVal']:.2f} ฿" if r["DDMVal"] else "-")
                        col2.metric(f"P/E {r['AutoPE']}x", f"{r['PEVal']:.2f} ฿" if r["PEVal"] else "-")
                        col3.metric("เป้าโบรคฯ", f"{r['Analyst']:.2f} ฿" if r["Analyst"] else "-")
                        col4.metric("Graham", f"{r['Graham']:.2f} ฿" if r["Graham"] else "-")
                    else:
                        col1.metric(f"P/E {r['AutoPE']}x", f"{r['PEVal']:.2f} ฿" if r["PEVal"] else "-")
                        col2.metric("DCF เงินสดจริง", f"{r['DCFVal']:.2f} ฿" if r["DCFVal"] else "-")
                        col3.metric("Graham", f"{r['Graham']:.2f} ฿" if r["Graham"] else "-")
                        col4.metric("เป้าโบรคฯ", f"{r['Analyst']:.2f} ฿" if r["Analyst"] else "-")

                    pe_str = f"{r['PE']:.1f}x" if r["PE"] else "-"
                    pbv_str = f"{r['PBV']:.2f}x" if r["PBV"] else "-"
                    roe_str = f"{r['ROE']*100:.1f}%" if r.get("ROE") is not None else "-"
                    div_str = f"{r['DivYield']:.2f}%" if r["DivYield"] else "-"
                    st.caption(f"P/E: `{pe_str}` • P/BV: `{pbv_str}` • ROE: `{roe_str}` • ปันผล: `{div_str}`")

                    # --- ปุ่ม AI วิเคราะห์เจาะลึกรายตัว ---
                    ai_cache_key = f"ai_deep_{r['Symbol']}"
                    if st.button(f"🤖 ให้ AI วิเคราะห์เจาะลึก {r['Symbol']}", key=f"btn_{ai_cache_key}", use_container_width=True):
                        if not api_keys_list:
                            st.error("กรุณาใส่ Gemini API Key ในเมนูด้านซ้ายก่อนนะครับ")
                        else:
                            with st.spinner(f"AI กำลังวิเคราะห์ {r['Symbol']} แบบเจาะลึก..."):
                                st.session_state[ai_cache_key] = ask_ai_deep_dive(r, api_keys_list)
                    if ai_cache_key in st.session_state:
                        st.markdown(st.session_state[ai_cache_key])
    
