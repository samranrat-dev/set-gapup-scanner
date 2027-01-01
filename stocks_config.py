# --- รายชื่อหุ้นแบ่งตามหมวดหมู่ (แก้ที่ไฟล์นี้ไฟล์เดียว) ---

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

# --- จับคู่กลุ่มธุรกิจสำหรับ Auto P/E & Auto MOS (ครบทั้ง SET50, SET100 และ mai) ---
MANUAL_SECTOR_MAP = {
    # 1. พลังงาน / โรงกลั่น / เดินเรือ / ปิโตรฯ / โภคภัณฑ์ / เกษตร -> P/E 8x, MOS 20%
    "PTT": "energy", "PTTEP": "energy", "TOP": "energy", "BCP": "energy",
    "SPRC": "energy", "IRPC": "energy", "BANPU": "energy", "OR": "energy",
    "PTG": "energy", "PRM": "energy", "RCL": "energy", "PSL": "energy",
    "PTTGC": "basic material", "IVL": "basic material", "SCC": "basic material",
    "SCGP": "basic material", "TASCO": "basic material", "STA": "basic material",
    "MGT": "basic material", "PPM": "basic material", "UKEM": "basic material",
    "TAKUNI": "energy", "NDR": "basic material", "PORT": "energy",

    # 2. ธนาคาร / การเงิน / สินเชื่อ / ประกัน -> P/E 9x, MOS 15%
    "BBL": "financial", "KBANK": "financial", "SCB": "financial", "KTB": "financial",
    "TTB": "financial", "TISCO": "financial", "KKP": "financial", "MTC": "financial",
    "SAWAD": "financial", "TIDLOR": "financial", "TLI": "financial", "KTC": "financial",
    "AEONTS": "financial", "BAM": "financial", "JMT": "financial", "THANI": "financial",
    "FSMART": "financial", "LIT": "financial",

    # 3. อสังหาฯ / นิคมฯ / ก่อสร้าง / วัสดุก่อสร้าง -> P/E 10x, MOS 20%
    "AP": "real estate", "SPALI": "real estate", "LH": "real estate", "SIRI": "real estate",
    "WHA": "real estate", "AMATA": "real estate", "CPN": "real estate", "AWC": "real estate",
    "CK": "real estate", "STEC": "real estate", "MBK": "real estate",
    "BROCK": "real estate", "LALIN": "real estate", "U": "real estate",
    "FLOYD": "real estate", "SMART": "real estate", "CHO": "real estate",
    "TMC": "real estate", "UREKA": "real estate",

    # 4. โรงไฟฟ้า / สาธารณูปโภค / ขนส่ง / โลจิสติกส์ -> P/E 12x, MOS 10%
    "GULF": "utility", "GPSC": "utility", "BGRIM": "utility", "EGCO": "utility",
    "RATCH": "utility", "CKP": "utility", "EA": "utility", "GUNKUL": "utility",
    "WHAUP": "utility", "BEM": "utility", "BTS": "utility", "AOT": "utility",
    "SJWD": "utility", "SAAM": "utility", "PIMO": "utility",

    # 5. การแพทย์ / สุขภาพ / เทคโนโลยี / ซอฟต์แวร์ / สื่อสาร -> P/E 18x, MOS 10%
    "BDMS": "health", "BH": "health", "BCH": "health", "CHG": "health",
    "PR9": "health", "MEGA": "health", "STGT": "health",
    "DOD": "health", "IP": "health", "MASTER": "health", "SAFE": "health",
    "WINMED": "health",
    "ADVANC": "tech", "INTUCH": "tech", "TRUE": "tech", "DELTA": "tech",
    "HANA": "tech", "KCE": "tech", "FORTH": "tech", "JAS": "tech",
    "BBIK": "tech", "BE8": "tech", "DITTO": "tech", "NETBAY": "tech",
    "SICT": "tech", "SIMAT": "tech", "TPS": "tech", "VCOM": "tech",
}
