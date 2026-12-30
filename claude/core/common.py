"""公共定义：文件名、提示信息、数据库连接、按日期导出。"""
import csv
import os
import sqlite3
from contextlib import contextmanager

GLOBAL_CONFIG = "config.json"
PRINT_RECORD_NAME = "print_record.db"
FACTORY_DATA_NAME = "factory_data.db"


class RuleError(Exception):
    """业务规则不通过，由界面按 level（warning/error）显示 title 和 message"""
    def __init__(self, level, title, message):
        super().__init__(message)
        self.level, self.title, self.message = level, title, message


@contextmanager
def open_db(path):
    """打开数据库：正常结束时提交，出错时回滚，最后关闭连接"""
    conn = sqlite3.connect(path)
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def print_db_path(db_dir):
    return os.path.join(db_dir, PRINT_RECORD_NAME) if db_dir else None


def scan_db_path(db_dir):
    return os.path.join(db_dir, FACTORY_DATA_NAME) if db_dir else None


def export_table(db_path, table, time_column, start_date, end_date, headers, save_path):
    """按本地日期范围（YYYY-MM-DD，含首尾）导出记录，返回条数"""
    with open_db(db_path) as conn:
        cursor = conn.execute(
            f"SELECT serial, datetime({time_column}, 'localtime'), notes FROM {table} "
            f"WHERE strftime('%Y-%m-%d', {time_column}, 'localtime') BETWEEN ? AND ?", (start_date, end_date))
        with open(save_path, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            count = 0
            for row in cursor:
                writer.writerow(row)
                count += 1
    return count
