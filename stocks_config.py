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
# ... โค้ด SET50_LIST, SET100_ONLY, MAI_LIST เดิม ...

MANUAL_SECTOR_MAP = {
    # พลังงาน / โรงกลั่น / เดินเรือ / โภคภัณฑ์ -> P/E 8x, MOS 20%
    "PTT": "energy", "PTTEP": "energy", "TOP": "energy", "BCP": "energy",
    "SPRC": "energy", "ESSO": "energy", "IRPC": "energy", "BANPU": "energy",
    "PTTGC": "basic material", "IVL": "basic material", "SCC": "basic material",
    "RCL": "energy", "PSL": "energy", "TTA": "energy",
    # ธนาคาร / การเงิน -> P/E 9x, MOS 15%
    "BBL": "financial", "KBANK": "financial", "SCB": "financial", "KTB": "financial",
    "TTB": "financial", "TISCO": "financial", "KKP": "financial", "TCAP": "financial",
    "MTC": "financial", "SAWAD": "financial", "TIDLOR": "financial", "TLI": "financial",
    "BLA": "financial", "KTC": "financial", "AEONTS": "financial",
    # อสังหาฯ -> P/E 10x, MOS 20%
    "AP": "real estate", "SPALI": "real estate", "LH": "real estate", "SIRI": "real estate",
    "ORI": "real estate", "QH": "real estate", "PSH": "real estate", "WHA": "real estate",
    "AMATA": "real estate", "CPN": "real estate", "AWC": "real estate",
    # โรงไฟฟ้า / สาธารณูปโภค -> P/E 12x, MOS 10%
    "GULF": "utility", "GPSC": "utility", "BGRIM": "utility", "EGCO": "utility",
    "RATCH": "utility", "CKP": "utility", "EA": "utility", "BCPG": "utility",
    # การแพทย์ / เทคฯ -> P/E 18x, MOS 10%
    "BDMS": "health", "BH": "health", "BCH": "health", "CHG": "health",
    "ADVANC": "tech", "INTUCH": "tech", "TRUE": "tech", "DELTA": "tech", "HANA": "tech", "KCE": "tech",
}
