"""对照测试：同样的输入分别交给 v5.0 原方法和 core，比较提示、文件和数据库内容。

运行（在本目录的上级目录）：python -m unittest discover -s tests
不会打开窗口，也不会使用真实数据库。
"""
import csv
import json
import os
import random
import re
import shutil
import sqlite3
import sys
import tempfile
import types
import unittest
from collections import deque
from dataclasses import replace
from datetime import datetime, timedelta
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import labelProcessor as v5
from core import bartender, comparison, config, expiration, labels, scanning, search
from core.common import RuleError


class Var:
    """代替tkinter变量和输入框"""
    def __init__(self, value=""):
        self.value = value
    def get(self): return self.value
    def set(self, value): self.value = value
    def delete(self, *a): self.value = ""
    def insert(self, index, text): self.value = text + self.value
    def config(self, **kw): self.__dict__.update(kw)
    def focus_set(self): pass


class Page:
    """不创建窗口，直接借用v5.0页面类的方法"""
    def __init__(self, cls, db_dir, **attrs):
        self._cls = cls
        self.controller = types.SimpleNamespace(config_data=attrs.pop("config", {"db_dir": db_dir}))
        self.__dict__.update(attrs)
    def __getattr__(self, name):
        value = getattr(self._cls, name)
        return types.MethodType(value, self) if isinstance(value, types.FunctionType) else value


def dump(folder):
    """文件夹内全部数据库记录和其他文件内容（时间列只比较是否存在）"""
    result = {}
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if name.endswith(".db"):
            conn = sqlite3.connect(path)
            for (table,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall():
                result[name, table] = [(r[0], bool(r[1]), r[2]) for r in conn.execute(f"SELECT * FROM {table} ORDER BY rowid")]
            conn.close()
        else:
            with open(path, "rb") as f:
                result[name] = f.read()
    return result


def outcome(func):
    """统一结果：('ok', 返回值)、('rule', 级别, 标题, 内容) 或 ('crash',)"""
    try:
        return ("ok", func())
    except RuleError as e:
        return ("rule", e.level, e.title, e.message)
    except Exception:
        return ("crash",)


class Base(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.old, self.new = os.path.join(self.root, "old"), os.path.join(self.root, "new")
        os.mkdir(self.old), os.mkdir(self.new)
        self.cwd = os.getcwd()
        self.messages = []
        for level in ("showinfo", "showwarning", "showerror"):
            patcher = mock.patch.object(v5.messagebox, level,
                                        lambda title, text, parent=None, level=level: self.messages.append((level[4:], title, text)))
            patcher.start()
            self.addCleanup(patcher.stop)
        self.rng = random.Random(20261230)

    def tearDown(self):
        os.chdir(self.cwd)
        shutil.rmtree(self.root, ignore_errors=True)

    def old_outcome(self, func):
        """v5.0：以最后一条警告/错误提示作为规则结果"""
        self.messages.clear()
        result = outcome(func)
        if result[0] == "ok" and self.messages and self.messages[-1][0] != "info":
            return ("rule", *self.messages[-1])
        return result

    def both(self, sql_file, script, params=()):
        """在两边数据库中写入相同的初始数据"""
        for folder in (self.old, self.new):
            conn = sqlite3.connect(os.path.join(folder, sql_file))
            conn.executescript(script)
            for query, rows in params:
                conn.executemany(query, rows)
            conn.commit()
            conn.close()

    def same_files(self):
        self.assertEqual(dump(self.old), dump(self.new))


PRINT_TABLE = "CREATE TABLE IF NOT EXISTS printed_serials (serial TEXT PRIMARY KEY, dump_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP, notes TEXT DEFAULT '正常打印');"
VALID_TABLE = "CREATE TABLE IF NOT EXISTS valid_serials (serial TEXT PRIMARY KEY, scan_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP, notes TEXT DEFAULT '正常入库');"
WASTE_TABLE = "CREATE TABLE IF NOT EXISTS waste_serials (serial TEXT, scan_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP, notes TEXT DEFAULT '扫描重复');"


class LabelTests(Base):
    def page(self, fields, folder):
        names = "A B C D E F G H_START H_AMOUNT J K L".split()
        variables = {n: Var(getattr(fields, n)) for n in names}
        variables["I"] = Var()
        page = Page(v5.LabelProductionFrame, folder, vars=variables, hstart_entry=variables["H_START"], hend_entry=Var(),
                    i_entry=Var(), result_entry=Var(), button_print=Var(), button_check=Var(),
                    config={"db_dir": folder, "work_dir": folder, "printer": "P", "bt_exe": "b.exe", "btw_path": "t.btw"})
        return page

    def random_fields(self):
        r = self.rng
        return labels.LabelFields(
            C=r.choice(["2026", "2027", "27"]), D=r.choice(["1", "01", "12"]), E=r.choice("012345"), F=r.choice("123456"),
            G=r.choice(["12", "Z "]), J=r.choice("123456"), K=r.choice(["", "ab", "abcdefg"]), L=r.choice(["", "x", "toolongvalue"]),
            H_START=r.choice(["1", "5", "0007", "9999998", "12"]), H_AMOUNT=r.choice(["1", "3", "10"]))

    def test_preview(self):
        for _ in range(500):
            fields = self.random_fields()
            fields.H_START = self.rng.choice([fields.H_START, ""])
            page = self.page(fields, self.old)
            page.update_result()
            self.assertEqual((page.result_entry.get(), page.hend_entry.get(), page.i_entry.get()),
                             (fields.serial(fields.H_START), fields.end_number(), fields.I))

    def test_prepare_and_record(self):
        seen = set()
        pool = [self.random_fields() for _ in range(6)]  # 少量组合反复使用，使序号经常重复
        for i in range(150):
            fields = replace(self.rng.choice(pool), H_START=self.rng.choice(["1", "5", "0007", "9999998", "12"]),
                             H_AMOUNT=self.rng.choice(["1", "3", "10"]))
            if i % 10 == 0:
                fields.H_AMOUNT = self.rng.choice(["", "x", "0", "-1"])
            page = self.page(fields, self.old)
            page.update_result() if fields.H_AMOUNT not in ("", "x") else page.calculate_i_value()
            cfg = dict(page.controller.config_data, db_dir=self.new, work_dir=self.new)
            old = self.old_outcome(page.check_and_prepare)
            next_start = None
            try:
                serials = labels.prepare_task(fields, cfg)
                new = ("ok", None)
            except labels.DuplicateSerial as e:
                next_start, new = e.next_start, ("rule", e.level, e.title, e.message)
            except RuleError as e:
                new = ("rule", e.level, e.title, e.message)
            except Exception:
                new = ("crash",)
            self.assertEqual(old, new)
            seen.add(old[0] + (old[3][:6] if old[0] == "rule" else ""))
            if next_start:
                self.assertEqual(page.vars["H_START"].get(), next_start)
            self.same_files()
            if new[0] == "ok":
                self.assertEqual(page.task_serials, serials)
                if self.rng.random() < .7:
                    calls, printed = {"old": [], "new": []}, {}
                    window = types.SimpleNamespace(isActive=False, activate=None, _hWnd=1, title="Bartender Designer - t.btw")

                    def start_new():
                        # 等待方式已有意改变（见test_bartender.py），此处只比较启动命令和按键
                        labels.record_printed(serials, cfg)
                        bartender.launch(cfg)
                        bartender.send_print(window)
                    for key, module, run in (("old", v5, page.do_button_print),
                                             ("new", bartender, start_new)):
                        log = calls[key]
                        window.activate = lambda: None
                        with mock.patch.object(module.subprocess, "Popen", lambda *a, **k: log.append((a, k))), \
                                mock.patch.object(module.time, "sleep", lambda s: None), \
                                mock.patch.object(module.gw, "getWindowsWithTitle", lambda t: [window]), \
                                mock.patch.object(bartender, "check_files", lambda c: None), \
                                mock.patch.object(bartender, "has_focus", lambda w: True), \
                                mock.patch.object(module.pyautogui, "press", log.append), \
                                mock.patch.object(module.pyautogui, "hotkey", lambda *k: log.append(k)):
                            printed[key] = outcome(run)[0]
                    self.assertEqual(calls["old"], calls["new"])
                    self.assertEqual(printed["old"], printed["new"])
                    seen.add("print " + printed["old"])
                    self.same_files()
        self.assertEqual(seen, {"ok", "crash", "rule与打印记录库", "print ok", "print crash"})

    def test_factory_conflict_and_missing_table(self):
        fields = labels.LabelFields(C="2027", D="01", H_AMOUNT="3")
        self.both("factory_data.db", VALID_TABLE, [("INSERT INTO valid_serials (serial) VALUES (?)", [(fields.serial(2),)])])
        for expected in ("rule", "crash"):
            page = self.page(fields, self.old)
            page.calculate_i_value()
            old = self.old_outcome(page.check_and_prepare)
            new = outcome(lambda: labels.prepare_task(fields, {"db_dir": self.new, "work_dir": self.new, "printer": "P"}))
            self.assertEqual(old, new)
            self.assertEqual(old[0], expected)
            self.same_files()
            self.both("factory_data.db", "DROP TABLE IF EXISTS valid_serials;")


class ExportTests(Base):
    def test_exports(self):
        rows = [(f"S{i}", (datetime(2026, 12, 30) + timedelta(hours=7 * i)).strftime("%Y-%m-%d %H:%M:%S"), "备注,\"x\"") for i in range(-12, 12)]
        self.both("print_record.db", PRINT_TABLE, [("INSERT INTO printed_serials VALUES (?,?,?)", rows)])
        scanning.init_db(self.old), scanning.init_db(self.new)
        self.both("factory_data.db", "", [(f"INSERT INTO {t} VALUES (?,?,?)", rows) for t in ("valid_serials", "waste_serials", "unlock_logs")])
        sizes = set()
        for start, end in (("2026-12-30", "2026-12-30"), ("2026-12-28", "2027-01-01"), ("2026-02-31", "2026-12-29"), ("2027-01-02", "2026-01-01")):
            parts = dict(zip(("YEAR", "MONTH", "DAY"), start.split("-"))), dict(zip(("YEAR", "MONTH", "DAY"), end.split("-")))
            variables = {f"EXPORT_{side}_{k}": Var(v) for side, p in zip(("START", "END"), parts) for k, v in p.items()}
            out = os.path.join(self.root, "a.csv"), os.path.join(self.root, "b.csv")
            with mock.patch.object(v5.filedialog, "asksaveasfilename", lambda **k: self.assertIn(start, k["initialfile"]) or out[0]):
                for kind in ("print", *scanning.EXPORTS):
                    self.messages.clear()
                    if kind == "print":
                        Page(v5.LabelProductionFrame, self.old, vars=variables).export_record_csv("打印记录")
                        count = labels.export_printed({"db_dir": self.new}, start, end, out[1])
                    else:
                        Page(v5.LabelScanFrame, self.old, vars=variables).export_record_csv(*scanning.EXPORTS[kind])
                        count = scanning.export_scans(self.new, kind, start, end, out[1])
                    with open(out[0], "rb") as a, open(out[1], "rb") as b:
                        self.assertEqual(a.read(), b.read())
                    self.assertEqual(int(re.search(r"共\s*(\d+)", self.messages[-1][2])[1]), count)
                    sizes.add(count)
        self.assertGreater(len(sizes), 2)


class ScanTests(Base):
    def test_scan_sequence(self):
        page = Page(v5.LabelScanFrame, self.old, entry=Var(), status_label=Var(), today_count_label=Var(), box_count_label=Var(),
                    box_product_type_label=Var(), history_listbox=mock.Mock(), last_ten=deque(maxlen=10), is_locked=False,
                    box_limit_entry=Var("100"), box_lock_btn=Var(), is_box_locked=False, box_limit=100, box_current_count=0)
        locked = []
        page.lock_system = lambda serial, message: locked.append(serial)
        page.refresh_db_connection()
        scanning.init_db(self.new)
        box = scanning.BoxCounter()
        results = set()
        for i in range(400):
            if i % 40 == 0:
                text = self.rng.choice(["5", "0", "-3", "abc", "7"])
                page.is_box_locked = False
                page.box_limit_entry.value = text
                page.toggle_box_lock()
                self.assertEqual(page.box_limit, box.set_limit(text))
            serial = self.rng.choice([f"YB5202701021200000{self.rng.randint(1, 60):02d}C0301A1".ljust(38), "short", "", "X" * 39])
            page.entry.value = serial
            before = len(locked)
            page.process_scan()
            result = scanning.register_scan(self.new, serial)
            results.add(result)
            if result == scanning.ACCEPTED:
                box.add(serial)
                self.assertTrue(page.status_label.text.startswith("录入成功"))
                self.assertEqual(page.box_product_type_label.text, f"当前产品类型：{box.product_type}")
            elif result == scanning.REJECTED:
                self.assertTrue(page.status_label.text.startswith("拒收"))
            self.assertEqual(len(locked) - before, result == scanning.DUPLICATE)
            self.assertEqual(page.box_current_count, box.count)
        self.assertEqual(results, {"accepted", "rejected", "duplicate", "ignored"})
        self.assertEqual(list(page.last_ten), scanning.recent_serials(self.new))
        page.load_recent_history()
        self.assertEqual(list(page.last_ten), scanning.recent_serials(self.new))
        page.update_today_count()
        self.assertEqual(page.today_count_label.text, str(scanning.today_count(self.new)))
        for name in ("张三", "", None):
            with mock.patch.object(v5.simpledialog, "askstring", mock.Mock(side_effect=["wrong", v5_scan_password(), name])):
                page.admin_password = v5_scan_password()
                page.show_unlock_dialog("S")
            scanning.log_unlock(self.new, "S", name)
        self.same_files()


def v5_scan_password():
    return "test-password"


class ComparisonTests(Base):
    def write(self, name, rows):
        path = os.path.join(self.root, name)
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            csv.writer(f).writerows([["h"] * 8] + rows)
        return path

    def test_reports(self):
        r, verdicts = self.rng, []
        out = os.path.join(self.root, "old.csv"), os.path.join(self.root, "new.csv")
        for _ in range(300):
            serials = [f"S{i}{r.choice(['', ' '])}" for i in range(r.randint(0, 8))]
            loss = r.choice([0, 0, .05, .4])
            scan = self.write("scan.csv", [[s, "t", r.choice(["正常入库"] * 6 + ["异常"])][:r.choice([3, 3, 2, 1])] for s in serials] + r.choice([[], [[]]]))
            files = {"check": [], "portrait": [], "laser": []}
            for kind in files:
                for n in range(r.randint(0, 3)):
                    kept = [s for s in serials if r.random() >= loss]
                    if kind == "check":
                        rows = [["", "", "", ""] + kept[i:i + 4] for i in range(0, len(kept), 4)] + [["x"]]
                    else:
                        rows = [["x", s, r.choice(["OK", "ok ", "OK", "NG" if loss else "OK"])][:r.choice([3, 3, 3, 3, 2])] for s in kept] + [[], ["", "", "OK"]]
                    files[kind].append(self.write(f"{kind}{n}.csv", rows))
            counts = {k: str(len(v)) for k, v in files.items()}
            if r.random() < .15:
                counts[r.choice(list(counts))] = r.choice(["9", "x", "-1", ""])
            path = r.choice([scan] * 15 + ["", scan + "missing"])
            shown = []
            page = Page(v5.LabelScanFrame, self.old, scan_csv_var=Var(path), compare_files=files,
                        compare_count_vars={k: Var(v) for k, v in counts.items()}, show_result_dialog=shown.append)
            with mock.patch.object(v5.filedialog, "asksaveasfilename", lambda **k: out[0]):
                old = self.old_outcome(page.compare_records)

            def run():
                selected = comparison.check_selection(path, {k: comparison.parse_count(v) for k, v in counts.items()}, files)
                result = comparison.compare(path, selected)
                comparison.write_report(result, out[1])
                verdicts.append(result.passed)
            self.assertEqual(old, outcome(run))
            if old[0] == "ok":
                self.assertEqual(shown, [verdicts[-1]])
                texts = []
                for p in out:
                    with open(p, encoding="utf-8-sig", newline="") as f:
                        texts.append(re.sub(r"生成时间: [\d\- :]+", "", f.read()))
                self.assertEqual(*texts)
        self.assertTrue(30 < sum(verdicts) < len(verdicts) - 30, (sum(verdicts), len(verdicts)))

    def test_adding_files(self):
        names = [f"{c}.csv" for c in "abcd"]
        for _ in range(300):
            required = self.rng.choice(["0", "1", "2", "3", "x"])
            files = self.rng.sample(names, self.rng.randint(0, 3))
            paths = tuple(self.rng.choice([n, n.upper()]) for n in self.rng.sample(names, self.rng.randint(0, 4)))
            page = Page(v5.LabelScanFrame, self.old, compare_files={"laser": list(files)}, compare_count_vars={"laser": Var(required)},
                        update_compare_status=lambda t: None)
            with mock.patch.object(v5.filedialog, "askopenfilenames", lambda **k: paths):
                self.messages.clear()
                page.add_compare_files("激光", "laser")
            expected, result = list(self.messages), list(files)
            try:
                count = comparison.parse_count(required)
                comparison.check_can_add("激光", count, files)
                if paths:
                    result, duplicates = comparison.add_files("激光", count, files, paths)
                    if duplicates:
                        self.assertEqual(expected.pop()[2], "以下文件已选择过，未重复添加：\n" + "\n".join(duplicates))
                self.assertEqual(expected, [])
            except RuleError as e:
                self.assertEqual(expected, [(e.level, e.title, e.message)])
            self.assertEqual(page.compare_files["laser"], result)


class SearchTests(Base):
    ENTRIES = ["print_record_entry", "print_time_entry", "print_notes_entry", "scan_record_entry", "scan_time_entry", "scan_notes_entry"]

    def check(self, serial, edit=None):
        page = Page(v5.DbSearchFrame, self.old, serial_entry=Var(serial), edit_notes_btn=Var(), save_notes_btn=Var(),
                    **{n: Var() for n in self.ENTRIES})
        page.search_record()
        printed, scanned = search.search(self.new, serial)
        self.assertEqual([getattr(page, n).get() for n in self.ENTRIES],
                         [printed.status, printed.time, printed.notes, scanned.status, scanned.time, scanned.notes])
        self.assertEqual((page.current_print_found, page.current_scan_found), (printed.found, scanned.found))
        if edit and (printed.found or scanned.found):
            page.print_notes_entry.value = page.scan_notes_entry.value = edit
            page.save_notes()
            search.save_notes(self.new, serial, edit if printed.found else None, edit if scanned.found else None)
            self.same_files()
        return printed.status, scanned.status

    def test_search_and_notes(self):
        seen = {self.check("AB")}
        self.both("print_record.db", "")
        self.both("factory_data.db", "")
        seen.add(self.check("AB"))
        t = "2026-12-30 01:02:03"
        self.both("print_record.db", PRINT_TABLE, [("INSERT INTO printed_serials VALUES (?,?,?)", [("A B", t, "n"), ("AB", t, "m"), ("C  D", t, None)])])
        self.both("factory_data.db", VALID_TABLE + WASTE_TABLE,
                  [("INSERT INTO valid_serials VALUES (?,?,?)", [("A B", t, "v"), ("E", None, "v")]),
                   ("INSERT INTO waste_serials VALUES (?,?,?)", [("A B", t, "w"), ("C D", t, "w"), ("C D", t, "w2")])])
        for serial in ("AB", "A B", " A B ", "CD", "C D", "E", "nothing"):
            seen.add(self.check(serial, " 新备注 "))
        self.assertEqual(seen, {("", ""), ("否", "否"), ("是", "是"), ("是", "是（重复）"), ("否", "是")})


class SettingsTests(Base):
    def test_expiration(self):
        self.assertEqual(expiration.RENEW_PASSWORD, v5.RENEW_PASSWORD)
        contents = [None, b"broken", b""] + [expiration.xor_encrypt(d.encode(), expiration.ENCRYPT_KEY)
                                             for d in ("2026-12-31", "2027-01-31", "2028-01-15", "2020-05-05", "2027-13-01")]
        for content in contents:
            results = []
            for folder, module in ((self.old, v5), (self.new, expiration)):
                os.chdir(folder)
                if os.path.exists("expiration.dat"):
                    os.remove("expiration.dat")
                if content is not None:
                    with open("expiration.dat", "wb") as f:
                        f.write(content)
                results.append((module.load_expiration_date(), module.get_days_until_expiration(), module.renew_expiration()))
            self.assertEqual(*results)
            self.same_files()

    def test_config(self):
        full = {"work_dir": "w", "btw_path": "b", "bt_exe": "e", "db_dir": "", "check_path": "", "printer": "打印机"}
        for missing in (None, "work_dir", "btw_path", "bt_exe", "printer", "db_dir"):
            values = dict(full, **({missing: ""} if missing else {}))
            os.chdir(self.old)
            page = Page(v5.SettingsFrame, self.old, entries={k: Var(v) for k, v in values.items() if k != "printer"}, printer_var=Var(values["printer"]))
            page.controller.refresh_all_frames = lambda: None
            old = self.old_outcome(page.save_settings)
            os.chdir(self.new)
            self.assertEqual(old, outcome(lambda: config.save_config(values)))
            self.same_files()
        for text in ("[{\"a\": 1}]", "broken", None):
            results = []
            for folder in (self.old, self.new):
                os.chdir(folder)
                os.path.exists("config.json") and os.remove("config.json")
                if text:
                    with open("config.json", "w") as f:
                        f.write(text)
                app = types.SimpleNamespace(config_data={})
                results.append(outcome(lambda: v5.IntegratedApp.load_global_config(app) or app.config_data) if folder == self.old
                               else outcome(config.load_config))
            self.assertEqual(*results)


if __name__ == "__main__":
    unittest.main()
