"""标签打印：序列号规则、重复检查、打印任务与打印记录。"""
import json
import os
from dataclasses import dataclass

from .common import RuleError, export_table, open_db, print_db_path, scan_db_path

CAPACITY_CODES = {"2": "030", "3": "060", "4": "120"}   # F-容量范围 -> 型号中的容量
VOLTAGE_CODES = {"0": "1", "1": "2", "4": "3"}          # E-相线电压 -> 型号中的电压


@dataclass
class LabelFields:
    """界面上的标签字段，均为文本；型号名I由E、F自动得出"""
    A: str = "Y"
    B: str = "B5"
    C: str = ""
    D: str = ""
    E: str = "0"
    F: str = "2"
    G: str = "12"
    H_START: str = "1"
    H_AMOUNT: str = "4000"
    J: str = "1"
    K: str = ""
    L: str = ""

    @property
    def I(self):
        return f"C{CAPACITY_CODES.get(self.F, '030')}{VOLTAGE_CODES.get(self.E, '1')}A"

    @property
    def prefix(self):
        return self.A + self.B + self.C.zfill(4) + self.D.zfill(2) + self.E + self.F + self.G.ljust(2)

    @property
    def suffix(self):
        return self.I + self.J + self.K.upper().ljust(5)[:5] + self.L.upper().ljust(6)[:6]

    def serial(self, h_value):
        return self.prefix + str(h_value).zfill(7)[:7] + self.suffix

    def end_number(self):
        return str(int(self.H_START or 0) + int(self.H_AMOUNT or 0) - 1).zfill(7)

    def task_serials(self):
        """本次任务的全部序列号（已知问题：编号超过9999999时截断为7位，会产生重复）"""
        start, amount = int(self.H_START), int(self.H_AMOUNT)
        return [self.serial(str(i).zfill(7)) for i in range(start, start + amount)]


class DuplicateSerial(RuleError):
    """与打印记录重复；next_start 为应改用的起始序号"""
    def __init__(self, max_h):
        super().__init__("error", "序列重复",
                         f"与打印记录库存在重复！\n最大重复H序号为:{max_h}\n现将起始序号设为:{max_h + 1}")
        self.next_start = str(max_h + 1)


def prepare_task(fields, config):
    """检查重复并写出打印任务文件，返回本次任务的全部序列号"""
    serials = fields.task_serials()
    db_dir = config.get("db_dir")
    placeholders = ','.join(['?'] * len(serials))
    # 数据库目录为空时此处报错（已知问题，见config.REQUIRED_KEYS）
    with open_db(print_db_path(db_dir)) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS printed_serials (serial TEXT PRIMARY KEY, dump_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP, notes TEXT DEFAULT '正常打印')")
        if conn.execute(f"SELECT serial FROM printed_serials WHERE serial IN ({placeholders})", serials).fetchone():
            max_h = conn.execute(
                "SELECT MAX(CAST(SUBSTR(serial, 14, 7) AS INTEGER)) FROM printed_serials WHERE serial LIKE ? AND serial LIKE ?",
                (f"{fields.prefix}%", f"%{fields.suffix}")).fetchone()[0] or 0
            raise DuplicateSerial(max_h)

    factory_db = scan_db_path(db_dir)
    if os.path.exists(factory_db):
        with open_db(factory_db) as conn:
            # 已知问题：扫描库存在但没有valid_serials表时报错，任务无法生成
            conflict = conn.execute(
                f"SELECT serial FROM valid_serials WHERE serial IN ({placeholders}) LIMIT 1", serials).fetchone()
        if conflict:
            raise RuleError("error", "序列重复", f"与扫描登记库冲突！\n代码 {conflict[0]} 已入库，禁止打印！")

    write_task_file(fields, config)
    return serials


def write_task_file(fields, config):
    """写出Bartender读取的 test.json"""
    data = {
        "A": fields.A, "B": fields.B, "C": fields.C.zfill(4), "D": fields.D.zfill(2),
        "E": fields.E, "F": fields.F, "G": fields.G.ljust(2),
        "H": fields.end_number()[:7],
        "I": fields.I.ljust(6), "J": fields.J,
        "K": fields.K.upper().ljust(5)[:5], "L": fields.L.upper().ljust(6)[:6],
        "AMOUNT": fields.H_AMOUNT,
        "PRINTER": config.get("printer"),
    }
    with open(os.path.join(config.get("work_dir"), "test.json"), "w", encoding="utf-8") as f:
        json.dump([data], f, indent=4, ensure_ascii=False)


def record_printed(serials, config):
    """登记为已打印（已知问题：在Bartender实际打印之前登记）"""
    with open_db(print_db_path(config.get("db_dir"))) as conn:
        conn.executemany("INSERT INTO printed_serials (serial) VALUES (?)", [(s,) for s in serials])


def export_printed(config, start_date, end_date, save_path):
    return export_table(print_db_path(config.get("db_dir")), "printed_serials", "dump_time", start_date, end_date,
                        ["打印序列号", "批量打印时间", "打印状态"], save_path)
