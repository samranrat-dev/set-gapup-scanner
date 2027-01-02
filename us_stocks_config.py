# --- รายชื่อหุ้นสหรัฐฯ ยอดนิยม แยกตามสไตล์ ---

# กลุ่ม Top Tech & Growth (Nasdaq 100 / S&P 500)
US_GROWTH_LIST = [
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AVGO",
    "COST", "NFLX", "AMD", "ADBE", "CRM", "INTU", "QCOM", "TXN",
    "AMAT", "ISRG", "BKNG", "NOW", "PANW", "PLTR", "CRWD", "UBER",
    "MELI", "SHOP", "SNOW", "SNPS", "CDNS", "KLAC", "LRCX", "MRVL",
    "ASML", "ARM", "APP", "AXON", "DXCM", "IDXX", "VRTX", "REGN"
]

# กลุ่ม Blue-Chip & Dividend (ปันผลสม่ำเสมอ / Dividend Aristocrats / SCHD)
US_DIVIDEND_LIST = [
    "KO", "PEP", "JNJ", "PG", "MCD", "WMT", "HD", "LOW", "ABBV",
    "MRK", "PFE", "BMY", "CVS", "UNH", "CVX", "XOM", "COP", "JPM",
    "BAC", "WFC", "GS", "MS", "BLK", "V", "MA", "TXN", "IBM",
    "CSCO", "VZ", "T", "O", "VICI", "MAIN", "SCHD", "MO", "PM",
    "CL", "KMB", "GIS", "SBUX", "TGT", "CAT", "DE", "MMM", "HON",
    "LMT", "RTX", "UPS", "NEE", "DUK", "SO"
]

# รวมทั้งหมด (ไม่ซ้ำ)
US_ALL_LIST = sorted(list(set(US_GROWTH_LIST + US_DIVIDEND_LIST)))

# ชื่อบริษัทภาษาไทย/อังกฤษแบบย่อ (สำรองกรณี Yahoo ไม่ส่งกลับมา)
US_STOCK_NAMES = {
    "AAPL": "Apple Inc.", "MSFT": "Microsoft", "NVDA": "NVIDIA", "AMZN": "Amazon",
    "GOOGL": "Alphabet (Google)", "META": "Meta Platforms", "TSLA": "Tesla",
    "AVGO": "Broadcom", "COST": "Costco", "NFLX": "Netflix", "AMD": "AMD",
    "KO": "Coca-Cola", "PEP": "PepsiCo", "JNJ": "Johnson & Johnson",
    "PG": "Procter & Gamble", "MCD": "McDonald's", "WMT": "Walmart",
    "HD": "Home Depot", "ABBV": "AbbVie", "JPM": "JPMorgan Chase",
    "BAC": "Bank of America", "V": "Visa", "MA": "Mastercard",
    "XOM": "ExxonMobil", "CVX": "Chevron", "O": "Realty Income (REIT)",
    "VZ": "Verizon", "T": "AT&T", "SBUX": "Starbucks", "NEE": "NextEra Energy",
    "PLTR": "Palantir", "CRWD": "CrowdStrike", "UBER": "Uber", "LLY": "Eli Lilly",
    "UNH": "UnitedHealth", "CAT": "Caterpillar", "LMT": "Lockheed Martin"
}

# แผนที่กลุ่มอุตสาหกรรมสำรอง (เพื่อให้ Auto P/E แม่นยำตลอดเวลา)
US_SECTOR_MAP = {
    "AAPL": "technology", "MSFT": "technology", "NVDA": "technology",
    "GOOGL": "technology", "META": "technology", "AVGO": "technology",
    "AMD": "technology", "ADBE": "technology", "CRM": "technology",
    "PLTR": "technology", "CRWD": "technology", "PANW": "technology",
    "JPM": "financial", "BAC": "financial", "WFC": "financial",
    "GS": "financial", "MS": "financial", "BLK": "financial",
    "V": "financial", "MA": "financial",
    "XOM": "energy", "CVX": "energy", "COP": "energy",
    "O": "real estate", "VICI": "real estate",
    "NEE": "utilities", "DUK": "utilities", "SO": "utilities",
    "JNJ": "healthcare", "ABBV": "healthcare", "MRK": "healthcare",
    "PFE": "healthcare", "UNH": "healthcare", "ISRG": "healthcare"
}
