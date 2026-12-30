import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import json
import os

SET50_LIST = {
    "ADVANC", "AOT", "AWC", "BBL", "BDMS", "BEM", "BGRIM", "BH", "BJC", "BTS",
    "CBG", "CENTEL", "COM7", "CPALL", "CPF", "CPN", "CRC", "DELTA", "EA", "EGCO",
    "GLOBAL", "GPSC", "GULF", "HMPRO", "INTUCH", "IVL", "KBANK", "KCE", "KTB", "KTC",
    "LH", "MINT", "MTC", "OR", "OSP", "PTT", "PTTEP", "PTTGC", "RATCH", "SAWAD",
    "SCB", "SCC", "SCGP", "TISCO", "TLI", "TOP", "TRUE", "TTB", "TU", "WHA"
}

SET100_ONLY = {
    "AMATA", "AP", "BAM", "BANPU", "BCP", "CHG", "CK", "CKP", "DOHOME", "ERW",
    "HANA", "ICHI", "JMT", "MEGA", "PLANB", "PRM", "PSL", "PTG", "RCL", "SABINA",
    "SIRI", "SJWD", "SPALI", "SPRC", "STA", "STGT", "TASCO", "TIDLOR", "TKN", "VGI",
    "AEONTS", "AURA", "BCH", "BTG", "COCOCO", "FORTH", "GUNKUL", "IRPC", "JAS", "JMART",
    "KKP", "MBK", "MOSHI", "PR9", "RBF", "SAPPE", "SISB", "STEC", "THANI", "WHAUP"
}

MAI_LIST = {
    "AU", "BBIK", "BE8", "BROCK", "CHO", "DITTO", "DOD", "FLOYD", "FSMART", "IP",
    "JKN", "KOOL", "LALIN", "LIT", "MASTER", "MGT", "MVP", "NETBAY", "NDR", "NEWS",
    "PIMO", "PORT", "PPM", "SAAM", "SAFE", "SICT", "SIMAT", "SMART", "SPVI", "TAKUNI",
    "TACC", "TMC", "TNP", "TPS", "U", "UKEM", "UREKA", "VCOM", "WINMED", "XO"
}

ALL_TICKERS = [f"{s}.BK" for s in sorted(SET50_LIST | SET100_ONLY | MAI_LIST)]

def main():
    os.makedirs("data_cache", exist_ok=True)
    end_date = datetime.now() + timedelta(days=1)
    start_date = end_date - timedelta(days=185)

    # 1. ดึงดัชนี SET / TDEX
    set_status = {"price": None, "chg": 0.0, "chg_pct": 0.0, "label": "SET", "date": ""}
    for sym in ["^SET.BK", "TDEX.BK"]:
        try:
            df = yf.Ticker(sym).history(period="10d")
            if df is not None and not df.empty:
                closes = df['Close'].dropna()
                if len(closes) >= 2:
                    last_c = float(closes.iloc[-1])
                    prev_c = float(closes.iloc[-2])
                    last_date = closes.index[-1].strftime("%Y-%m-%d")
                    chg = last_c - prev_c
                    chg_pct = (chg / prev_c) * 100
                    set_status = {
                        "price": last_c, "chg": chg, "chg_pct": chg_pct,
                        "label": "SET" if sym == "^SET.BK" else "SET (อ้างอิง TDEX)",
                        "date": last_date
                    }
                    break
        except Exception:
            continue

    with open("data_cache/set_status.json", "w", encoding="utf-8") as f:
        json.dump(set_status, f, ensure_ascii=False)

    # 2. ดึงหุ้นทั้งหมด 140 ตัว
    print(f"Downloading {len(ALL_TICKERS)} tickers...")
    data = yf.download(
        ALL_TICKERS,
        start=start_date.strftime("%Y-%m-%d"),
        end=end_date.strftime("%Y-%m-%d"),
        group_by="ticker",
        threads=True,
        progress=False
    )
    data.to_pickle("data_cache/stocks_data.pkl")

    meta = {
        "updated_at": (datetime.utcnow() + timedelta(hours=7)).strftime("%Y-%m-%d %H:%M น."),
        "tickers_count": len(ALL_TICKERS)
    }
    with open("data_cache/meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False)
    print("Done!", meta)

if __name__ == "__main__":
    main()
