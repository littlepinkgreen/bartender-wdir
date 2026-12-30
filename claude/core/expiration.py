"""使用期限：加密保存在工作目录的 expiration.dat 中。"""
import calendar
import os
from datetime import datetime

EXPIRATION_FILE = "expiration.dat"
RENEW_PASSWORD = "admin990507"
ENCRYPT_KEY = b"admin990507"
DEFAULT_DATE = datetime(2027, 2, 1)


def xor_encrypt(data, key):
    return bytes([b ^ key[i % len(key)] for i, b in enumerate(data)])


def load_expiration_date():
    """读取期限日期；文件不存在或无法识别时写入并返回默认日期"""
    if os.path.exists(EXPIRATION_FILE):
        try:
            with open(EXPIRATION_FILE, "rb") as f:
                text = xor_encrypt(f.read(), ENCRYPT_KEY).decode("utf-8").strip()
            return datetime.strptime(text, "%Y-%m-%d")
        except Exception:
            pass
    save_expiration_date(DEFAULT_DATE)
    return DEFAULT_DATE


def save_expiration_date(date):
    with open(EXPIRATION_FILE, "wb") as f:
        f.write(xor_encrypt(date.strftime("%Y-%m-%d").encode("utf-8"), ENCRYPT_KEY))


def get_days_until_expiration():
    return (load_expiration_date().date() - datetime.now().date()).days


def renew_expiration():
    """续期至原期限的下个月最后一天（已知问题：从原期限而非今天起算，过期较久时续期后仍可能过期）"""
    current = load_expiration_date()
    year, month = (current.year + 1, 1) if current.month == 12 else (current.year, current.month + 1)
    new_date = datetime(year, month, calendar.monthrange(year, month)[1])
    save_expiration_date(new_date)
    return new_date
