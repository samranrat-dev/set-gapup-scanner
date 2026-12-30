import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import google.generativeai as genai
from PIL import Image
import json
import re
from datetime import datetime, timedelta

st.set_page_config(
    page_title="SET Gap-Up Scanner Pro",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="collapsed"
)

SET_UNIVERSE = [
    "ADVANC.BK", "AOT.BK", "AWC.BK", "BANPU.BK", "BBL.BK", "BCP.BK", "BDMS.BK",
    "BEM.BK", "BGRIM.BK", "BH.BK", "BJC.BK", "BTS.BK", "CBG.BK", "CENTEL.BK",
    "COM7.BK", "CPALL.BK", "CPF.BK", "CPN.BK", "CRC.BK", "DELTA.BK", "EA.BK",
    "EGCO.BK", "GLOBAL.BK", "GPSC.BK", "GULF.BK", "HMPRO.BK", "INTUCH.BK",
    "IVL.BK", "KBANK.BK", "KCE.BK", "KTB.BK", "KTC.BK", "LH.BK", "MINT.BK",
    "MTC.BK", "OR.BK", "OSP.BK", "PTT.BK", "PTTEP.BK", "PTTGC.BK", "RATCH.BK",
    "SAWAD.BK", "SCB.BK", "SCC.BK", "SCGP.BK", "TISCO.BK", "TLI.BK", "TOP.BK",
    "TRUE.BK", "TTB.BK", "TU.BK", "WHA.BK", "AMATA.BK", "AP.BK", "BAM.BK",
    "CHG.BK", "CK.BK", "CKP.BK", "DOHOME.BK", "ERW.BK", "HANA.BK", "ICHI.BK",
    "JMT.BK", "MEGA.BK", "PLANB.BK", "PRM.BK", "PSL.BK", "PTG.BK", "RCL.BK",
    "SABINA.BK", "SIRI.BK", "SJWD.BK", "SPALI.BK", "SPRC.BK", "STA.BK", "STGT.BK",
    "TASCO.BK", "TIDLOR.BK", "TKN.BK", "VGI.BK"
]

# --- ดึงข้อมูลดัชนี SET Index (เช็กสภาวะตลาดรวม) ---
@st.cache_data(ttl=600)
def get_set_index_status():
    try:
        df = yf.download("^SET.BK", period="5d", progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df.dropna()
        if len(df) >= 2:
            last_close = float(df['Close'].iloc[-1])
            prev_close = float(df['Close'].iloc[-2])
            chg = last_close - prev_close
            chg_pct = (chg / prev_close) * 100
            return last_close, chg, chg_pct
    except Exception:
        pass
    return None, 0.0, 0.0

# --- ปัดเศษตาม Tick Size ของ SET ---
def round_to_set_tick(price: float) -> float:
    if price < 2: tick = 0.01
    elif price < 5: tick = 0.02
    elif price < 10: tick = 0.05
    elif price < 25: tick = 0.10
    elif price < 100: tick = 0.25
    elif price < 200: tick = 0.50
    elif price < 400: tick = 1.00
    else: tick = 2.00
    return round(round(price / tick) * tick, 2)

# --- คำนวณจุดขาย TP1, TP2, SL ---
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

# --- คำนวณ Indicator ---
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
    df['High20D'] = df['High'].shift(1).rolling(window=20).max()
    prev_close = df['Close'].shift(1)
    tr = pd.concat([
        df['High'] - df['Low'],
        (df['High'] - prev_close).abs(),
        (df['Low'] - prev_close).abs()
    ], axis=1).max(axis=1)
    df['ATR14'] = tr.rolling(window=14).mean()
    return df

# --- AI อ่านรูปภาพ Streaming (รองรับหลาย API Key อัตโนมัติ) ---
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
    st.subheader("🎯 เป้ากำไร / จุดตัดขาดทุน")
    tp1_setting = st.slider("เป้าเปิดโดดปลอดภัย TP1 (%)", 1.0, 5.0, 2.5, step=0.5)
    tp2_setting = st.slider("เป้าวิ่งแรง TP2 (%)", 3.0, 10.0, 5.0, step=0.5)
    sl_setting = st.slider("จุดยอมแพ้ Stop Loss (%)", 1.0, 5.0, 2.5, step=0.5)
    st.divider()
    st.subheader("🛡️ กรองช่วงการบวก (กันดอย)")
    min_chg_pct = st.number_input("บวกขั้นต่ำ (%)", 0.0, 5.0, 0.5, step=0.5)
    max_chg_pct = st.number_input("บวกสูงสุดไม่เกิน (%)", 3.0, 15.0, 6.5, step=0.5)
    st.divider()
    min_score = st.slider("คะแนนขั้นต่ำ (แท็บสแกน)", 50, 95, 75, step=5)
    min_val = st.number_input("มูลค่าซื้อขายขั้นต่ำ (ล้านบาท)", 5, 500, 30, step=10)
    max_picks = st.selectbox("จำนวน Top Picks", [1, 2, 3, 5], index=2)

# --- ส่วนหัว + แถบเตือนสภาวะตลาดรวม SET Index ---
st.title("🚀 SET Gap-Up Scanner Pro")
set_val, set_chg, set_chg_pct = get_set_index_status()
if set_val is not None:
    if set_chg <= -15:
        st.error(f"⚠️ **สภาวะตลาดรวม (SET):** {set_val:,.2f} ({set_chg:+.2f} จุด / {set_chg_pct:+.2f}%) — ตลาดลบหนัก! แนะนำลดขนาดไม้หรือถือเงินสด")
    elif set_chg <= -5:
        st.warning(f"🟡 **สภาวะตลาดรวม (SET):** {set_val:,.2f} ({set_chg:+.2f} จุด / {set_chg_pct:+.2f}%) — ตลาดผันผวน คัดเฉพาะตัวเกรด A+ เท่านั้น")
    else:
        st.success(f"🟢 **สภาวะตลาดรวม (SET):** {set_val:,.2f} ({set_chg:+.2f} จุด / {set_chg_pct:+.2f}%) — ตลาดเอื้อต่อการเทรดเปิดโดด")
else:
    st.info("ℹ️ กำลังรอข้อมูลดัชนี SET Index จาก Yahoo Finance (รีเฟรชใหม่อีกครั้งหากไม่ขึ้น)")
tab1, tab2 = st.tabs(["🔍 1. สแกนหุ้นทั้งตลาด", "📸 2. ยืนยันด้วยภาพ Streaming"])

# ==================== แท็บที่ 1: สแกนทั้งตลาด ====================
with tab1:
    st.caption(f"กรองเฉพาะหุ้นที่บวก {min_chg_pct:.1f}% ถึง {max_chg_pct:.1f}% (ไม่ไล่ราคาหุ้นที่บวกแรงเกินไปจนเสี่ยงโดนขายตอนเปิด)")
    if st.button("🔍 สแกนหาหุ้น Top Picks ทันที", type="primary", use_container_width=True):
        progress = st.progress(0, text="กำลังดึงข้อมูลหุ้น...")
        results = []
        end_date = datetime.now() + timedelta(days=1)
        start_date = end_date - timedelta(days=120)
        data = yf.download(SET_UNIVERSE, start=start_date.strftime("%Y-%m-%d"), end=end_date.strftime("%Y-%m-%d"), group_by="ticker", threads=True, progress=False)

        for i, sym in enumerate(SET_UNIVERSE):
            progress.progress((i + 1) / len(SET_UNIVERSE), text=f"วิเคราะห์ {sym.replace('.BK', '')}")
            try:
                if sym in data.columns.levels[0]:
                    df = data[sym].dropna()
                    if len(df) < 55: continue
                    df = calculate_indicators(df)
                    t, p = df.iloc[-1], df.iloc[-2]
                    o, h, l, c, v = float(t['Open']), float(t['High']), float(t['Low']), float(t['Close']), float(t['Volume'])
                    prev_c = float(p['Close'])
                    chg_pct = ((c - prev_c) / prev_c) * 100
                    atr = float(t['ATR14']) if pd.notna(t['ATR14']) else 0.0
                    val_mb = (c * v) / 1_000_000
                    rng = h - l

                    # กรองพื้นฐาน + กันหุ้นบวกแรงเกินไปในวันเดียว
                    if val_mb < min_val or rng <= 0 or c <= o: continue
                    if chg_pct < min_chg_pct or chg_pct > max_chg_pct: continue

                    score = 0
                    reasons = [f"{chg_pct:+.2f}%"]
                    if (c - l) / rng >= 0.85:
                        score += 20; reasons.append("ปิดจ่อ High")
                    avg_v = float(t['AvgVol10D']) if pd.notna(t['AvgVol10D']) else 0
                    rvol = v / avg_v if avg_v > 0 else 0
                    if rvol >= 1.8:
                        score += 20; reasons.append(f"วอลุ่มพุ่ง {rvol:.1f}x")
                    elif rvol >= 1.3:
                        score += 10
                    high20 = float(t['High20D']) if pd.notna(t['High20D']) else h * 2
                    if c >= high20:
                        score += 20; reasons.append("เบรก 20 วัน")
                    elif c >= high20 * 0.98:
                        score += 10; reasons.append("จ่อเบรก")
                    if c > float(t['EMA20']) > float(t['EMA50']):
                        score += 15; reasons.append("เทรนด์ขาขึ้น")
                    if (h - c) / rng <= 0.15:
                        score += 10; reasons.append("ไส้บนสั้น")
                    rsi = float(t['RSI14']) if pd.notna(t['RSI14']) else 50
                    if 55 <= rsi <= 73:
                        score += 10; reasons.append(f"RSI {rsi:.0f}")
                    if float(t['MACD']) > float(t['Signal']) and float(t['Hist']) > float(p['Hist']):
                        score += 5; reasons.append("MACD เร่ง")

                    if score >= min_score:
                        plan = calc_trade_plan(c, l, atr, tp1_setting, tp2_setting, sl_setting)
                        results.append({
                            "Symbol": sym.replace(".BK", ""),
                            "Score": score, "Price": c, "ChgPct": chg_pct,
                            "RVOL": rvol, "ValueMB": val_mb,
                            "Reasons": " • ".join(reasons), "Plan": plan
                        })
            except Exception:
                continue

        progress.empty()
        results = sorted(results, key=lambda x: (x["Score"], x["RVOL"]), reverse=True)[:max_picks]
        if not results:
            st.warning(f"🛑 ไม่มีหุ้นผ่านเกณฑ์ {min_score} คะแนน (ช่วง +{min_chg_pct:.1f}% ถึง +{max_chg_pct:.1f}%)")
        else:
            for r in results:
                pl = r["Plan"]
                with st.container(border=True):
                    c1, c2, c3, c4 = st.columns([2, 1, 1, 1])
                    c1.subheader(f"{r['Symbol']}")
                    c1.caption(r['Reasons'])
                    c2.metric("คะแนน", f"{r['Score']}/100")
                    c3.metric("ราคาล่าสุด", f"{r['Price']:.2f} ฿", f"{r['ChgPct']:+.2f}%")
                    c4.metric("RVOL", f"{r['RVOL']:.1f}x")
                    st.markdown("**📋 แผนตั้งขายวันถัดไป (Tick Size SET)**")
                    p1, p2, p3, p4 = st.columns(4)
                    p1.metric("🟢 TP1", f"{pl['tp1']:.2f} ฿", f"{pl['gain1_pct']:+.2f}%")
                    p2.metric("🚀 TP2", f"{pl['tp2']:.2f} ฿", f"{pl['gain2_pct']:+.2f}%")
                    p3.metric("🔴 SL", f"{pl['sl']:.2f} ฿", f"{pl['loss_pct']:+.2f}%", delta_color="inverse")
                    p4.metric("⚖️ R:R", f"1 : {pl['rr']:.2f}")

# ==================== แท็บที่ 2: ยืนยันจากรูป Streaming ====================
with tab2:
    st.subheader("📸 อัปโหลดภาพหน้าจอ Quote จากแอป Streaming")
    st.caption("ปรับน้ำหนักคะแนนใหม่: เน้น **ต้นทุนเฉลี่ย (Average)** และ **ช่วงการบวกที่ปลอดภัย** มากขึ้น ลดการโดนหลอกด้วยกำแพง Bid/Offer")

    uploaded_file = st.file_uploader("เลือกรูปแคปหน้าจอหุ้น (JPG/PNG)", type=["jpg", "jpeg", "png"])
    if uploaded_file is not None:
        img = Image.open(uploaded_file)
        st.image(img, caption="ภาพที่คุณอัปโหลด", width=260)

        if st.button("🤖 ให้ AI วิเคราะห์และคำนวณจุดขาย", type="primary", use_container_width=True):
            if not api_keys_list:
                st.error("⚠️ กรุณาใส่ Gemini API Key ในเมนูตั้งค่าด้านซ้ายก่อนนะครับ")
            else:
                with st.spinner("กำลังอ่านตัวเลขจากภาพและวิเคราะห์..."):
                    try:
                        parsed, used_idx = extract_streaming_data(img, api_keys_list)
                        st.caption(f"✅ วิเคราะห์สำเร็จด้วย API Key ลำดับที่ {used_idx}")
                        if not parsed or "symbol" not in parsed:
                            st.error("ไม่สามารถอ่านข้อมูลจากภาพได้ กรุณาใช้ภาพหน้าจอแท็บ Quote แบบเต็มหน้า")
                        else:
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

                            # --- สูตรคะแนน 100 เต็มฉบับปรับสมดุลกันหลอก ---
                            score = 0
                            details = []

                            # 1. Close-to-High (20 คะแนน)
                            rng = high - low
                            close_pos = (price - low) / rng if rng > 0 else 0
                            if close_pos >= 0.85:
                                score += 20; details.append(("✅ ปิดใกล้จุดสูงสุดของวัน", f"โซน {close_pos*100:.0f}% ของแท่ง (+20)"))
                            elif close_pos >= 0.70:
                                score += 12; details.append(("🟡 ปิดค่อนข้างดี", f"โซน {close_pos*100:.0f}% ของแท่ง (+12)"))
                            else:
                                details.append(("❌ ปิดไม่สวย", f"โซน {close_pos*100:.0f}% ของแท่ง (+0)"))

                            # 2. ราคาสูงกว่าต้นทุนเฉลี่ยวันนี้ Average (20 คะแนน - โกหกยากที่สุด)
                            if price > avg_p:
                                diff_avg = ((price - avg_p) / avg_p) * 100
                                score += 20; details.append(("✅ ยืนเหนือต้นทุนเฉลี่ยวันนี้ (Average)", f"{price:.2f} > {avg_p:.2f} (+{diff_avg:.2f}%) (+20)"))
                            else:
                                details.append(("❌ หลุดต้นทุนเฉลี่ยวันนี้", f"{price:.2f} < {avg_p:.2f} (+0)"))

                            # 3. วอลุ่มจริง RVOL (15 คะแนน)
                            rvol = vol / avg_vol10 if avg_vol10 > 0 else 0
                            if rvol >= 1.5:
                                score += 15; details.append(("✅ วอลุ่มเข้าจริง (Real-Time)", f"{rvol:.1f}x ของค่าเฉลี่ย 10 วัน (+15)"))
                            elif rvol >= 1.0:
                                score += 8; details.append(("🟡 วอลุ่มปกติ", f"{rvol:.1f}x ของค่าเฉลี่ย 10 วัน (+8)"))
                            else:
                                details.append(("❌ วอลุ่มบางกว่าปกติ", f"{rvol:.1f}x ของค่าเฉลี่ย 10 วัน (+0)"))

                            # 4. ช่วง %Change ที่ปลอดภัย ไม่ไล่ราคา (10 คะแนน)
                            if min_chg_pct <= chg_pct <= max_chg_pct:
                                score += 10; details.append(("✅ %Change อยู่ในโซนปลอดภัย", f"{chg_pct:+.2f}% (ไม่บวกแรงเกินไป) (+10)"))
                            elif chg_pct > max_chg_pct:
                                score += 3; details.append(("⚠️ บวกแรงไปแล้วในวันเดียว", f"{chg_pct:+.2f}% (เสี่ยงเปิดแล้วโดนขาย) (+3)"))
                            else:
                                details.append(("🟡 ยังไม่ค่อยมีแรงส่ง", f"{chg_pct:+.2f}% (+0)"))

                            # 5. แนวต้าน 20 วัน (15 คะแนน)
                            if price >= high20 * 0.99:
                                score += 15; details.append(("✅ เบรก/จ่อเบรก High 20 วัน", f"{price:.2f} vs แนวต้าน {high20:.2f} (+15)"))
                            else:
                                details.append(("🟡 ยังไม่ผ่านแนวต้าน 20 วัน", f"แนวต้าน {high20:.2f} (+0)"))

                            # 6. เทรนด์หลัก EMA (10 คะแนน)
                            if price > ema20 > ema50:
                                score += 10; details.append(("✅ เทรนด์หลักเป็นขาขึ้น", f"EMA20={ema20:.2f} > EMA50={ema50:.2f} (+10)"))
                            elif price > ema20:
                                score += 6; details.append(("🟡 ยืนเหนือ EMA20 ได้", f"EMA20={ema20:.2f} (+6)"))
                            else:
                                details.append(("❌ อยู่ใต้ EMA20", f"EMA20={ema20:.2f} (+0)"))

                            # 7. Bid/Offer 5 ช่อง (ลดเหลือ 10 คะแนน กันโดน Spoofing)
                            if bid_offer_ratio >= 1.1:
                                score += 10; details.append(("✅ ฝั่ง Bid หนุนดี", f"Bid/Offer = {bid_offer_ratio:.2f}x (+10)"))
                            elif bid_offer_ratio >= 0.7:
                                score += 6; details.append(("🟡 Bid/Offer สูสีกัน", f"Bid/Offer = {bid_offer_ratio:.2f}x (+6)"))
                            else:
                                score += 2; details.append(("⚠️ Offer หนา (อาจขวางจริงหรือตั้งหลอก)", f"Bid {total_bid:,.0f} vs Offer {total_offer:,.0f} ({bid_offer_ratio:.2f}x) (+2)"))

                            st.divider()
                            verdict = "🔥 น่าซื้อ ATC (โอกาสเปิดโดดสูง)" if score >= 80 else ("🟡 กลางๆ / แบ่งไม้เล็กหรือรอยืนยัน" if score >= 65 else "🛑 ไม่ควรห่อข้าม (ความเสี่ยงสูง)")
                            st.subheader(f"ผลยืนยันหุ้น: {sym} — {score}/100 คะแนน")
                            st.info(f"**คำแนะนำ:** {verdict}")

                            with st.container(border=True):
                                st.markdown(f"### 🎯 แผนราคาขายวันถัดไป **{sym}** (ราคาเข้า {price:.2f} ฿)")
                                p1, p2, p3, p4 = st.columns(4)
                                p1.metric("🟢 TP1 (เปิดโดด)", f"{plan['tp1']:.2f} ฿", f"{plan['gain1_pct']:+.2f}%")
                                p2.metric("🚀 TP2 (ไปต่อ)", f"{plan['tp2']:.2f} ฿", f"{plan['gain2_pct']:+.2f}%")
                                p3.metric("🔴 SL (คัดผิดทาง)", f"{plan['sl']:.2f} ฿", f"{plan['loss_pct']:+.2f}%", delta_color="inverse")
                                p4.metric("⚖️ R:R", f"1 : {plan['rr']:.2f}")

                            m1, m2, m3, m4 = st.columns(4)
                            m1.metric("ราคาปัจจุบัน", f"{price:.2f} ฿", f"{chg_pct:+.2f}%")
                            m2.metric("มูลค่า (MB)", f"{val_mb:.1f} ลบ.")
                            m3.metric("Bid รวม 5 ช่อง", f"{total_bid:,.0f}")
                            m4.metric("Offer รวม 5 ช่อง", f"{total_offer:,.0f}")

                            st.write("**รายละเอียดการตรวจสอบทีละข้อ:**")
                            for title, desc in details:
                                st.write(f"- {title} : {desc}")

                    except Exception as e:
                        st.error(f"เกิดข้อผิดพลาด: {e}")
