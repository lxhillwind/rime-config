from argparse import ArgumentParser
from collections import defaultdict
from contextlib import contextmanager
from io import StringIO
from pathlib import Path
import re
from unicodedata import combining, normalize


ROOT = Path(__file__).resolve().parent
PINYIN_DATA_PATH = "third_party/pinyin-data/pinyin.txt"
LEVEL1_DATA_PATH = "third_party/common-standard-chinese-characters-table/level-1.txt"
SHANREN_ROOTS_PATH = "third_party/ShanRenMaLTS/src/data/字根码表.csv"
SHANREN_SPLITS_PATH = "third_party/ShanRenMaLTS/src/data/单字表.csv"

# 首屏覆盖补丁排在三码前两位之后.
THREE_CODE_PRIORITY_FROM_3 = {
    "ykc": "莹萦",  # "萦" 的补充字根不好记忆, 所以放在首屏.
}
# 这些三码有一级字按字频排在非一级字之后, 落在首屏外.
# 从第 3 位起优先排一级字, 保留空格和分号的候选.
# 全局启用会抬高一级字的罕见读音, 却不能增加一级字的首屏覆盖.
THREE_CODE_LEVEL1_FIRST = ("bie", "jiu", "jkc", "liu", "pie", "qis", "wuh", "yjt")
# 已有更短入口或读音少见的字放在同级字之后, 避免固定整组候选顺序.
THREE_CODE_LEVEL1_DEFERRED = {
    "bie": "辟",
    "wuh": "无",
}
# 按编码手工指定固定单字的前几位. 四码仍给首选词组留位.
FIXED_CODE_PRIORITY_FROM_1 = {
    "jbj": "近金紧",
    "aoc": "熬敖遨",  # 其他上方为 "敖" 的字, 可通过补充的末根来推断.
    "bie": "鼻臂髀避痹璧壁",  # "髀" "痹" 等字的字根不好记忆, 所以放在首屏.
}

FLYPY_INITIAL = {key: key for key in "bpmfdtnlgkhjqxrzcswy"} | {"zh": "v", "ch": "i", "sh": "u"}
FLYPY_FINAL = {
    "a": "a", "o": "o", "e": "e", "i": "i", "u": "u", "v": "v",
    "ai": "d", "ei": "w", "ao": "c", "ou": "z", "an": "j", "en": "f",
    "ang": "h", "eng": "g", "ia": "x", "ie": "p", "iao": "n", "iu": "q",
    "ian": "m", "in": "b", "iang": "l", "ing": "k", "iong": "s", "ong": "s",
    "ua": "x", "uo": "o", "uai": "k", "ui": "v", "uan": "r", "un": "y",
    "uang": "l", "ueng": "g", "ue": "t", "ve": "t", "van": "r", "vn": "y",
}
FLYPY_WITHOUT_INITIAL = {
    "a": "aa", "o": "oo", "e": "ee", "ai": "ai", "ei": "ei", "ao": "ao", "ou": "ou",
    "an": "an", "en": "en", "ang": "ah", "eng": "eg", "er": "er", "n": "en", "ng": "eg",
}


def records(filename, pattern):
    with (ROOT / filename).open(encoding="utf-8-sig") as source:
        for line in source:
            if match := re.fullmatch(pattern, line.rstrip("\r\n")):
                yield match.groups()


def apply_shanren_shapes(shapes, chars):
    roots = defaultdict(set)
    for char, key in records(SHANREN_ROOTS_PATH, r"(.)\t([A-Za-z])[A-Za-z]*\t.*"):
        roots[char].add(key.lower())

    # 成字字根沿用整字原码, 字表无可用拆分的字符也用原码兜底.
    eligible = (chars & shapes.keys()) - roots.keys()
    last_keys = defaultdict(set)
    for char, last_root in records(SHANREN_SPLITS_PATH, r"(.)\t[^\t]*([^\t])\t[^\t]*\t[^\t]*"):
        if char in eligible and last_root in roots:
            last_keys[char].update(roots[last_root])
    for char, keys in last_keys.items():
        shapes[char] = {code[0] + key for code in shapes[char] for key in keys}


@contextmanager
def generated_output(filename):
    path = ROOT / filename
    with StringIO() as output:
        yield output
        content = output.getvalue().encode("utf-8")
    try:
        previous = path.read_bytes()
    except FileNotFoundError:
        previous = None
    if content != previous:
        path.write_bytes(content)


def read_8105():
    filename = "cn_dicts/8105.dict.yaml"
    readings = []
    with (ROOT / filename).open(encoding="utf-8-sig") as source:
        lines = enumerate(source, 1)
        for _, line in lines:
            if line.strip() == "...":
                break

        for line_number, line in lines:
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            match = re.fullmatch(r"(.)\t([^\t]+)\t(\d+)", line.rstrip("\r\n"))
            if not match:
                raise ValueError(f"{filename} 第 {line_number} 行应为以制表符分隔的单字、编码和权重.")
            char, sound, weight = match.groups()
            if not re.fullmatch(r"[a-z]{2}", sound):
                raise ValueError(
                    f"{filename} 第 {line_number} 行「{char}」的编码 {sound!r} 不是两位小鹤双拼. "
                    "请先参考 quanpin_shared.dict.yaml 文件头的命令将全拼转为小鹤双拼, 再运行本脚本."
                )
            readings.append((char, sound, int(weight)))

    if not readings:
        raise ValueError(f"{filename} 中没有单字记录, 请检查文件内容.")
    return readings


def pinyin_readings():
    for codepoint, readings in records(PINYIN_DATA_PATH, r"U\+([0-9A-Fa-f]+):\s*([^#\s]+)(?:\s+#.*)?\s*"):
        char = chr(int(codepoint, 16))
        for pinyin in readings.split(","):
            yield char, pinyin


def write_pinyin_dictionary(readings):
    with generated_output("_pinyin_data.dict.yaml") as output:
        output.write(
            "# encoding: utf-8\n"
            f"# 由 gen-flypy-shanren.py 从 {PINYIN_DATA_PATH} 生成.\n"
            "---\n"
            "name: _pinyin_data\n"
            "version: '2024-08-10'\n"
            "sort: original\n"
            "...\n"
        )
        for char, pinyin in readings:
            output.write(f"{char}\t{pinyin}\n")


def flypy_reading(pinyin):
    decomposed = normalize("NFD", pinyin.lower()).replace("u\u0308", "v")
    syllable = "".join(char for char in decomposed if not combining(char))
    if syllable in FLYPY_WITHOUT_INITIAL:
        return FLYPY_WITHOUT_INITIAL[syllable]
    initial_length = 2 if syllable[:2] in FLYPY_INITIAL else 1
    initial, final = syllable[:initial_length], syllable[initial_length:]
    if initial in {"j", "q", "x", "y"} and final.startswith("v"):
        final = "u" + final[1:]
    if initial in FLYPY_INITIAL and final in FLYPY_FINAL:
        return FLYPY_INITIAL[initial] + FLYPY_FINAL[final]
    return None


def dictionary_header(name, import_tables=()):
    header = [
        "# encoding: utf-8",
        "# 由 gen-flypy-shanren.py 生成.",
        "---",
        f"name: {name}",
        'version: "0.1"',
        "sort: by_weight",
        "use_preset_vocabulary: false",
    ]
    if import_tables:
        header.append("import_tables:")
        header.extend(f"  - {table}" for table in import_tables)
    return "\n".join([*header, "...", ""])


def add(index, code, char, weight):
    index[code][char] = max(index[code].get(char, 0), weight)


def write_weighted_dictionary(name, index, import_tables=()):
    with generated_output(f"{name}.dict.yaml") as output:
        output.write(dictionary_header(name, import_tables))
        for code, chars in sorted(index.items()):
            for char, weight in sorted(chars.items()):
                output.write(f"{char}\t{code}\t{weight}\n")


def ranked(index):
    return {
        code: sorted(entries, key=lambda char: (-entries[char], char))
        for code, entries in index.items()
    }


def write_auxiliary_ini(filename, fixed, syllables):
    with generated_output(filename) as output:
        output.write("# 由 gen-flypy-shanren.py 生成. 四码能拆成两个 8105 音节时才给词组留首位.\n")
        for code, chars in sorted(fixed.items()):
            first_rank = 2 if len(code) == 4 and code[:2] in syllables and code[2:] in syllables else 1
            for rank, char in enumerate(chars, first_rank):
                output.write(f"{code},{rank}={char}\n")


def write_auxiliary_hints(shapes):
    with generated_output("lua/flypy-shanren.tsv") as output:
        output.write("字\t筛词键\t候选提示\n")
        for char, codes in sorted(shapes.items()):
            two_key = {code for code in codes if len(code) == 2}
            keys_with_full_code = {code[0] for code in two_key}
            keys = "".join(sorted({code[0] for code in codes}))
            hint_codes = two_key | (set(keys) - keys_with_full_code)
            output.write(f"{char}\t{keys}\t{'/'.join(sorted(hint_codes))}\n")


def extra_candidates(shapes, allowed_chars, shanren_weights, pinyin_data):
    extra = defaultdict(dict)
    for char, pinyin in pinyin_data:
        if char in allowed_chars or char not in shapes:
            continue
        sound = flypy_reading(pinyin)
        if sound is None:
            continue
        weight = shanren_weights[char]
        add(extra, sound, char, weight)
        for shape in shapes[char]:
            add(extra, sound + shape[0], char, weight)
            if len(shape) == 2:
                add(extra, sound + shape, char, weight)
    return extra


def extend_candidates(candidates, extra):
    # 扩充读音来源时, 本地字表的候选顺序仍作为同码优先级.
    full = dict(candidates)
    for code, chars in ranked(extra).items():
        if len(code) == 2:
            continue
        existing = full.get(code, [])
        full[code] = existing + [char for char in chars if char not in existing]
    return full


def apply_fixed_priority(fixed, code, priority):
    chars = fixed.get(code)
    if chars is None or not set(priority) <= set(chars) or len(set(priority)) != len(priority):
        raise ValueError(f"固定单字补丁与候选不匹配: {code} {priority}")
    fixed[code] = list(priority) + [char for char in chars if char not in priority]


def build_fixed(candidates, level1_chars=None):
    short = {char for code, chars in candidates.items() if len(code) <= 2 for char in chars[:len(code)]}
    fixed = dict(candidates)
    for code, chars in candidates.items():
        if len(code) != 3:
            continue
        front = [char for char in chars if char not in short][:2]
        # 其他字不足两个时, 保持简码字的原优先级来补位.
        front = (front + [char for char in chars if char in short])[:2]
        priority = THREE_CODE_PRIORITY_FROM_3.get(code, "")
        if not set(priority) <= set(chars):
            raise ValueError(f"三码补丁与码表不匹配: {code} {priority}")
        promoted = front + [char for char in priority if char not in front]
        fixed[code] = promoted + [char for char in chars if char not in promoted]

    if level1_chars is not None:
        for code in THREE_CODE_LEVEL1_FIRST:
            front = fixed[code][:2]
            tail = [char for char in candidates[code] if char not in front]
            deferred = THREE_CODE_LEVEL1_DEFERRED.get(code, "")
            fixed[code] = front + sorted(tail, key=lambda char: (char not in level1_chars, char in deferred))

    for code, priority in FIXED_CODE_PRIORITY_FROM_1.items():
        if len(code) == 3:
            apply_fixed_priority(fixed, code, priority)
        elif len(code) != 4:
            raise ValueError(f"固定单字补丁只支持三、四码: {code}")

    # 多音字在一个读音下有简码, 仍要能用另一个读音输入全码.
    early = defaultdict(set)
    for code, chars in fixed.items():
        if len(code) < 4:
            early[code[:2]].update(chars[:2])
    for code, chars in candidates.items():
        if len(code) == 4:
            shorter = early[code[:1]] | early[code[:2]]
            fixed[code] = [char for char in chars if char not in shorter]
    for code, priority in FIXED_CODE_PRIORITY_FROM_1.items():
        if len(code) == 4:
            apply_fixed_priority(fixed, code, priority)
    return fixed


def main(full_ini=None):
    readings = read_8105()
    pinyin_data = list(pinyin_readings())
    allowed_chars = {char for char, _, _ in readings}
    syllables = {sound for _, sound, _ in readings}
    all_shapes = defaultdict(set)
    shanren_weights = defaultdict(int)
    for char, code, weight in records("ShanRenMaLTS.words.dict.yaml", r"(.)\t([a-z]+)\t(\d+)"):
        all_shapes[char].add(code[:2])
        shanren_weights[char] = max(shanren_weights[char], int(weight))
    apply_shanren_shapes(all_shapes, allowed_chars | {char for char, _ in pinyin_data})
    shapes = {char: all_shapes[char] for char in allowed_chars if char in all_shapes}

    script = defaultdict(dict)
    lookup = defaultdict(dict)
    three = defaultdict(dict)
    four = defaultdict(dict)
    missing_shapes = set()
    for char, sound, weight in readings:
        add(lookup, sound, char, weight)
        if char not in shapes:
            missing_shapes.add(char)
            continue
        for shape in shapes[char]:
            add(script, sound + "_" + shape, char, weight)
            add(three, sound + shape[0], char, weight)
            if len(shape) == 2:
                add(four, sound + shape, char, weight)
    if missing_shapes:
        raise ValueError(f"山人码表缺少字: {''.join(sorted(missing_shapes))}")
    # 反查也要接受已从普通输入全码中剔除的简码字.
    lookup.update(three)
    lookup.update(four)

    short = defaultdict(dict)
    for code, rank, char in records("lua/flypy-short.ini", r"([a-z]{1,2}),(\d+)=(.)"):
        add(short, code, char, 100 - int(rank))
    short_candidates = ranked(short)
    for code, chars in short_candidates.items():
        entries = lookup[code]
        max_weight = max(entries.values(), default=0)
        for rank, char in enumerate(reversed([char for char in chars if char != "|"]), 1):
            entries[char] = max_weight + rank

    candidates = short_candidates | ranked(three) | ranked(four)
    level1_chars = {char for (char,) in records(LEVEL1_DATA_PATH, r"([^#\s])")}
    fixed = build_fixed(candidates, level1_chars)

    name = "_flypy_shanren_fixed"
    with generated_output(f"{name}.dict.yaml") as output:
        output.write(dictionary_header(name))
        for code, chars in sorted(fixed.items()):
            for rank, char in enumerate(chars, 1):
                output.write(f"{char}\t{code}\t{len(chars) - rank + 1}\n")

    write_pinyin_dictionary(pinyin_data)
    write_weighted_dictionary("flypy_shanren", script, ("cn_dicts/base",))

    extra = extra_candidates(all_shapes, allowed_chars, shanren_weights, pinyin_data)
    for code, entries in extra.items():
        existing = lookup[code]
        # 山人原始权重与 8105 字频的量级不同, 同码时保留普通反查候选在前.
        weight_offset = max(entries.values()) + 1
        lookup[code] = entries | {char: weight + weight_offset for char, weight in existing.items()}
    write_weighted_dictionary("_flypy_shanren_lookup", lookup)

    write_auxiliary_ini("lua/flypy-shanren.ini", fixed, syllables)
    write_auxiliary_hints(shapes)
    if full_ini is not None:
        full = build_fixed(extend_candidates(candidates, extra))
        full_ini.parent.mkdir(parents=True, exist_ok=True)
        write_auxiliary_ini(full_ini, full, syllables)


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--full-ini", type=Path, metavar="PATH", help="导出供其他输入法使用的全字集 INI")
    args = parser.parse_args()
    main(args.full_ini.expanduser().resolve() if args.full_ini is not None else None)
