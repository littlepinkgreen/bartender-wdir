"""数据库检索与备注修改。"""
import os
import sqlite3
from dataclasses import dataclass

from .common import open_db, print_db_path, scan_db_path


@dataclass
class Record:
    """一侧（打印或扫描）的检索结果；status 为空表示数据库文件不存在"""
    status: str = ""
    time: str = ""
    notes: str = ""

    @property
    def found(self):
        return self.status.startswith("是")


def _find(conn, table, time_column, serial):
    """先精确匹配，再忽略空格匹配"""
    query = f"SELECT {time_column}, notes FROM {table} WHERE "
    return (conn.execute(query + "serial = ?", (serial,)).fetchone()
            or conn.execute(query + "REPLACE(serial, ' ', '') = ?", (serial.replace(" ", ""),)).fetchone())


def _search(path, tables, serial):
    if not path or not os.path.exists(path):
        return Record()
    try:
        with open_db(path) as conn:
            for table, time_column, status in tables:
                row = _find(conn, table, time_column, serial)
                if row:
                    return Record(status, str(row[0]) if row[0] else "", row[1] or "")
    except sqlite3.OperationalError:
        pass
    return Record("否")


def search(db_dir, serial):
    """返回 (打印记录, 扫描记录)（已知问题：时间为UTC，与导出文件中的本地时间不同）"""
    serial = serial.strip()
    return (_search(print_db_path(db_dir), [("printed_serials", "dump_time", "是")], serial),
            _search(scan_db_path(db_dir), [("valid_serials", "scan_time", "是"),
                                           ("waste_serials", "scan_time", "是（重复）")], serial))


def save_notes(db_dir, serial, print_notes=None, scan_notes=None):
    """保存备注；为None的一侧不修改"""
    serial = serial.strip().replace(" ", "")
    where = "SET notes = ? WHERE REPLACE(serial, ' ', '') = ?"
    if print_notes is not None and os.path.exists(print_db_path(db_dir)):
        with open_db(print_db_path(db_dir)) as conn:
            conn.execute(f"UPDATE printed_serials {where}", (print_notes.strip(), serial))
    if scan_notes is not None and os.path.exists(scan_db_path(db_dir)):
        with open_db(scan_db_path(db_dir)) as conn:
            if conn.execute(f"UPDATE valid_serials {where}", (scan_notes.strip(), serial)).rowcount == 0:
                conn.execute(f"UPDATE waste_serials {where}", (scan_notes.strip(), serial))
