"""扫描入库：入库登记、重复拦截、装箱计数、解锁登记与导出。"""
import os
import sqlite3
from datetime import datetime

from .common import export_table, open_db, scan_db_path

SERIAL_LENGTH = 38
ACCEPTED, REJECTED, DUPLICATE, IGNORED = "accepted", "rejected", "duplicate", "ignored"

# 导出类型 -> (文件名前缀, 数据表, 序列号列名, 状态列名)
EXPORTS = {
    "valid": ("扫描录入记录", "valid_serials", "扫描序列号", "录入状态"),
    "waste": ("重复废弃记录", "waste_serials", "报错序列号", "报错原因"),
    "unlock": ("解锁记录", "unlock_logs", "触发序列号", "解锁人"),
}


def init_db(db_dir):
    with open_db(scan_db_path(db_dir)) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS valid_serials (serial TEXT PRIMARY KEY, scan_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP, notes TEXT DEFAULT '正常入库')")
        conn.execute("CREATE TABLE IF NOT EXISTS waste_serials (serial TEXT, scan_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP, notes TEXT DEFAULT '扫描重复')")
        conn.execute("CREATE TABLE IF NOT EXISTS unlock_logs (serial TEXT, scan_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP, notes TEXT)")


def register_scan(db_dir, serial):
    """登记一次扫描，返回结果类型（已知问题：只检查长度，不检查格式及是否打印过）"""
    if not db_dir or not serial:
        return IGNORED
    if len(serial) != SERIAL_LENGTH:
        return REJECTED
    with open_db(scan_db_path(db_dir)) as conn:
        try:
            conn.execute("INSERT INTO valid_serials (serial) VALUES (?)", (serial,))
            return ACCEPTED
        except sqlite3.IntegrityError:
            conn.execute("INSERT INTO waste_serials (serial) VALUES (?)", (serial,))
            return DUPLICATE


def recent_serials(db_dir, limit=10):
    """最近入库的序列号，新的在前"""
    path = scan_db_path(db_dir)
    if not path or not os.path.exists(path):
        return []
    with open_db(path) as conn:
        return [row[0] for row in conn.execute("SELECT serial FROM valid_serials ORDER BY rowid DESC LIMIT ?", (limit,))]


def today_count(db_dir):
    """今日入库数量（已知问题：入库时间为UTC，与本地日期比较，北京时间8点前后会有偏差）"""
    if not db_dir:
        return 0
    try:
        with open_db(scan_db_path(db_dir)) as conn:
            return conn.execute("SELECT COUNT(*) FROM valid_serials WHERE DATE(scan_time) = ?",
                                (datetime.now().strftime("%Y-%m-%d"),)).fetchone()[0]
    except sqlite3.OperationalError:
        return 0


def log_unlock(db_dir, serial, name):
    """登记解锁人（已知问题：姓名为空时同样登记并解锁）"""
    with open_db(scan_db_path(db_dir)) as conn:
        conn.execute("INSERT INTO unlock_logs (serial, notes) VALUES (?, ?)", (serial, name))


def export_scans(db_dir, kind, start_date, end_date, save_path):
    _, table, serial_name, state_name = EXPORTS[kind]
    return export_table(scan_db_path(db_dir), table, "scan_time", start_date, end_date,
                        [serial_name, "录入时间", state_name], save_path)


class BoxCounter:
    """装箱计数：超过每箱数量后从1重新开始"""
    def __init__(self, limit=100):
        self.limit, self.count, self.product_type = limit, 0, None

    def set_limit(self, text):
        """设定每箱数量：无效输入按100，小于1按1；返回实际采用的数量"""
        try:
            self.limit = max(int(text), 1)
        except ValueError:
            self.limit = 100
        return self.limit

    def add(self, serial):
        if len(serial) >= SERIAL_LENGTH:
            self.product_type = serial[20:26]
        self.count = 1 if self.count + 1 > self.limit else self.count + 1
        return self.count

    def clear(self):
        self.count = 0
