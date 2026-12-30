"""入库记录与绝缘/画像/激光检测文件的比对。"""
import csv
import os
from dataclasses import dataclass
from datetime import datetime

from .common import RuleError

COMPARE_TYPES = [("绝缘", "check"), ("画像", "portrait"), ("激光", "laser")]


def parse_count(text):
    """设定数量：0或正整数，无效时返回None"""
    try:
        count = int(text)
    except ValueError:
        return None
    return count if count >= 0 else None


def check_can_add(type_name, required, files):
    """选择文件之前的检查"""
    if required is None:
        raise RuleError("warning", "提示", f"{type_name}文件数量必须是0或正整数！")
    if len(files) >= required:
        raise RuleError("warning", "提示", f"{type_name}文件设定为{required}个，已选{len(files)}个。\n如需更换请先清空，如需增加请先修改数量。")


def add_files(type_name, required, files, paths):
    """累计添加文件，返回 (新的文件列表, 重复而未添加的文件名)"""
    known = {os.path.normcase(os.path.abspath(p)) for p in files}
    new_files, duplicates = [], []
    for path in paths:
        key = os.path.normcase(os.path.abspath(path))
        if key in known:
            duplicates.append(os.path.basename(path))
        else:
            known.add(key)
            new_files.append(path)
    if len(files) + len(new_files) > required:
        raise RuleError("warning", "提示", f"{type_name}文件还需{required - len(files)}个，本次选择了{len(new_files)}个，未添加，请重新选择。")
    return files + new_files, duplicates


def check_selection(scan_path, counts, files):
    """比对前的检查。counts/files 以类型标识为键；返回 [(类型名称, 路径, 类型标识)]"""
    if not scan_path:
        raise RuleError("warning", "提示", "请选择扫描CSV文件！")
    if not os.path.exists(scan_path):
        raise RuleError("error", "错误", "扫描CSV文件不存在！")
    selected, problems = [], []
    for type_name, file_type in COMPARE_TYPES:
        required, chosen = counts[file_type], files[file_type]
        if required is None:
            problems.append(f"{type_name}：数量必须是0或正整数")
        elif len(chosen) != required:
            problems.append(f"{type_name}：需要{required}个，已选{len(chosen)}个")
        selected.extend((type_name, path, file_type) for path in chosen)
    if problems:
        raise RuleError("warning", "提示", "比对文件数量与设定不一致：\n" + "\n".join(problems))
    if not selected:
        raise RuleError("warning", "提示", "请至少设定并选择一个比对文件（绝缘/画像/激光）！")
    for type_name, path, _ in selected:
        if not os.path.exists(path):
            raise RuleError("error", "错误", f"{type_name}CSV文件不存在！\n{path}")
    return selected


@dataclass
class ComparisonResult:
    scan_path: str
    selected: list      # [(类型名称, 路径, 类型标识)]
    scanned: set        # 参与比对的入库序列号
    abnormal: list      # [(序列号, 状态)]，非“正常入库”，不参与比对
    qualified: dict     # {类型名称: 合格序列号集合}

    @property
    def missing(self):
        return {name: self.scanned - serials for name, serials in self.qualified.items()}

    @property
    def passed(self):
        """已知问题：扫描文件没有有效数据时也判为合格"""
        return not any(self.missing.values())


def _rows(path):
    with open(path, 'r', encoding='utf-8-sig') as f:
        reader = csv.reader(f)
        next(reader, None)
        yield from (row for row in reader if row)


def _read_scan_file(path):
    scanned, abnormal = set(), []
    for row in _rows(path):
        serial = row[0].strip()
        status = row[2].strip() if len(row) > 2 else "正常入库"
        if status == "正常入库":
            scanned.add(serial)
        else:
            abnormal.append((serial, status))
    return scanned, abnormal


def _read_qualified(path, file_type):
    if file_type == "check":
        # 绝缘文件：第5-8列为序列号（已知问题：不读取检测结果）
        return {cell.strip() for row in _rows(path) for cell in row[4:8] if cell.strip()}
    # 画像/激光文件：第二列为序列号，第三列为OK时计入（已知问题：同一序列号另有NG时仍计入）
    return {row[1].strip() for row in _rows(path) if len(row) > 2 and row[2].strip().upper() == "OK" and row[1].strip()}


def compare(scan_path, selected):
    """读取文件并比对；同类多个文件合并后再判定"""
    scanned, abnormal = _read_scan_file(scan_path)
    qualified = {}
    for type_name, path, file_type in selected:
        qualified.setdefault(type_name, set()).update(_read_qualified(path, file_type))
    return ComparisonResult(scan_path, selected, scanned, abnormal, qualified)


def write_report(result, save_path, now=None):
    now = now or datetime.now()
    missing = {name: serials for name, serials in result.missing.items() if serials}
    counts = [f"{name}{sum(1 for n, *_ in result.selected if n == name)}个" for name in result.qualified]
    lines = [
        ["比对结果报告"],
        [f"生成时间: {now.strftime('%Y-%m-%d %H:%M:%S')}"],
        [f"扫描文件: {result.scan_path}"],
        [f"参与比对的文件: {', '.join(counts)}"],
        [],
        *[[f"{name}文件: {path}"] for name, path, _ in result.selected],
        [],
        [f"扫描入库数据共{len(result.scanned)}条"],
        *[[f"{name}合格数据共{len(serials)}条"] for name, serials in result.qualified.items()],
    ]
    if result.passed:
        lines += [["所有扫描入库数据均在参与比对的合格数据中找到"], ["本次比对结果：合格"]]
    else:
        lines += [[f"扫描入库数据中有{len(serials)}条在{name}合格数据中未找到"] for name, serials in missing.items()]
        lines += [[], ["未找到的序列号:"]]
        for serial in sorted(set().union(*missing.values())):
            not_in = [name for name, serials in missing.items() if serial in serials]
            lines.append([serial, f"未在{', '.join(not_in)}合格数据中找到"])
        lines.append(["本次比对结果：不合格"])
    if result.abnormal:
        lines += [[], [f"注：扫描文件中有{len(result.abnormal)}条非\"正常入库\"状态的序列号未参与比对："], ["序列号", "状态"]]
        lines += [list(item) for item in sorted(result.abnormal)]
    with open(save_path, 'w', newline='', encoding='utf-8-sig') as f:
        csv.writer(f).writerows(lines)
