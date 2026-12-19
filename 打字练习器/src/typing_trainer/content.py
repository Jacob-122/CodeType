"""内置示例、难度路线和示例选择规则。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .models import PartSpec, RouteSpec, Sample, StageSpec


LANGUAGES = ["Python", "JavaScript", "C++", "Java"]
OPTIONAL_LANGUAGES = ["TypeScript", "Go", "Rust"]
SLOT_RANGES: dict[str, tuple[int, int]] = {
    "A": (280, 350),
    "B": (300, 350),
    "B1": (300, 350),
    "B2": (300, 350),
    "C": (420, 600),
    "C1": (300, 400),
    "C2": (300, 400),
    "C3": (150, 300),
    "D1": (1200, 1500),
    "D2": (600, 800),
    "D1_two": (400, 500),
    "D2_two": (400, 500),
    "D3": (400, 500),
    "E": (2000, 2500),
}
SLOT_TITLES = {
    "A": "热身：小工具函数",
    "B": "进阶：数据清洗",
    "B1": "进阶：数值处理",
    "B2": "进阶：文本整理",
    "C": "挑战：组合逻辑",
    "C1": "挑战：集合与统计",
    "C2": "挑战：规则与格式化",
    "C3": "事件备用片段",
    "D1": "长程：基础算法集",
    "D2": "事件2：新的算法片段",
    "D1_two": "双段：序列工具",
    "D2_two": "双段：映射工具",
    "D3": "事件3：替换算法",
    "E": "终章：综合工具模块",
}
SLOT_NAMES_FOR_UI = {
    **{k: k for k in ["A", "B", "B1", "B2", "C", "C1", "C2", "C3", "D1", "D2", "D3", "E"]},
    "D1_two": "D1（双段阶段）",
    "D2_two": "D2（双段阶段）",
}


def _padding(amount: int, marker: str, indent: str) -> str:
    """生成恰好 amount 个字符的合法注释/空行填充。"""
    if amount <= 0:
        return ""
    sentence = "Keep a steady rhythm, type every line, and review the result. "
    prefix = indent + marker
    full_payload = 56
    full_line_len = len(prefix) + full_payload + 1
    output = ""
    remaining = amount
    # 所有填充都保持为短注释行，避免生成超长的单行注释导致窄屏截断。
    while remaining > full_line_len:
        payload = (sentence * 4)[:full_payload]
        output += prefix + payload + "\n"
        remaining -= full_line_len
    if remaining >= len(prefix) + 2:
        payload_len = remaining - len(prefix) - 1
        payload = (sentence * 4)[:payload_len]
        output += prefix + payload + "\n"
        remaining = 0
    output += "\n" * remaining
    return output


def _assemble(prefix: str, blocks: list[str], footer: str, lo: int, hi: int,
              marker: str, indent: str = "", indent_blocks: bool = False) -> str:
    target = lo + min(30, max(12, (hi - lo) // 2))
    parts = [prefix]
    used = 0
    while used < 120:
        block = blocks[used % len(blocks)].replace("__I__", str(used + 1))
        if indent_blocks:
            lines = block.rstrip("\n").splitlines()
            block = "\n".join((indent + line) if line else "" for line in lines) + "\n\n"
        if len("".join(parts)) + len(block) + len(footer) > target:
            break
        parts.append(block)
        used += 1
    base = "".join(parts)
    amount = target - len(base) - len(footer)
    if amount < 0:
        raise ValueError(f"无法在 {lo}-{hi} 内排版示例")
    result = base + _padding(amount, marker, indent) + footer
    if not lo <= len(result) <= hi:
        raise ValueError(f"示例长度 {len(result)} 不在 {lo}-{hi} 内")
    return result


PY_BLOCKS = [
    """def is_even___I__(n):
    return n % 2 == 0

""",
    """def clamp___I__(n, low, high):
    return max(low, min(n, high))

""",
    """def unique___I__(items):
    return sorted(set(items))

""",
    """def largest___I__(values):
    return max(values) if values else None

""",
    """def square___I__(n):
    return n * n

""",
    """def average___I__(values):
    return sum(values) / len(values) if values else 0.0

""",
    """def initials___I__(name):
    return "".join(word[0].upper() for word in name.split())

""",
    """def mask___I__(text):
    return "*" * max(0, len(text) - 4) + text[-4:]

""",
    """def title___I__(name):
    return " ".join(part.capitalize() for part in name.split())

""",
    """def chunk___I__(items, size):
    return [items[pos:pos + size] for pos in range(0, len(items), size)]

""",
    """def total_prices___I__(values, scale=1.0):
    total = 0.0
    for value in values:
        if value > 0:
            total += value * scale
    return round(total, 2)

""",
    """def count_words___I__(lines):
    counts = {}
    for line in lines:
        for word in line.lower().split():
            counts[word] = counts.get(word, 0) + 1
    return counts

""",
]


def _python(lo: int, hi: int) -> str:
    prefix = '"""Small utility collection for daily typing practice."""\n\n'
    footer = '\nif __name__ == "__main__":\n    print("practice ready")\n'
    return _assemble(prefix, PY_BLOCKS, footer, lo, hi, "# ")


JS_BLOCKS = [
    """function isEven__I__(n) {
  return n % 2 === 0;
}

""",
    """function clamp__I__(n, low, high) {
  return Math.max(low, Math.min(n, high));
}

""",
    """function unique__I__(items) {
  return [...new Set(items)].sort();
}

""",
    """function largest__I__(values) {
  return values.length ? Math.max(...values) : null;
}

""",
    """function square__I__(n) {
  return n * n;
}

""",
    """function average__I__(values) {
  return values.length ? values.reduce((a, b) => a + b, 0) / values.length : 0;
}

""",
    """function initials__I__(name) {
  return name.split(/\\s+/).map((word) => word[0].toUpperCase()).join("");
}

""",
    """function mask__I__(text) {
  return "*".repeat(Math.max(0, text.length - 4)) + text.slice(-4);
}

""",
    """function chunk__I__(items, size) {
  const groups = [];
  for (let i = 0; i < items.length; i += size) groups.push(items.slice(i, i + size));
  return groups;
}

""",
    """function totalPrices__I__(values, scale = 1) {
  let total = 0;
  for (const value of values) {
    if (value > 0) total += value * scale;
  }
  return Number(total.toFixed(2));
}

""",
]


def _javascript(lo: int, hi: int) -> str:
    prefix = "// Small utility collection for daily typing practice.\n\n"
    footer = '\nconsole.log("practice ready");\n'
    return _assemble(prefix, JS_BLOCKS, footer, lo, hi, "// ")


CPP_BLOCKS = [
    """bool isEven__I__(int n) {
    return n % 2 == 0;
}

""",
    """int clamp__I__(int n, int low, int high) {
    return std::max(low, std::min(n, high));
}

""",
    """int square__I__(int n) {
    return n * n;
}

""",
    """int largest__I__(const std::vector<int>& values) {
    return values.empty() ? 0 : *std::max_element(values.begin(), values.end());
}

""",
    """double average__I__(const std::vector<double>& values) {
    if (values.empty()) return 0.0;
    double total = 0.0;
    for (double value : values) total += value;
    return total / values.size();
}

""",
    """std::string mask__I__(const std::string& text) {
    if (text.size() <= 4) return text;
    return std::string(text.size() - 4, '*') + text.substr(text.size() - 4);
}

""",
    """std::vector<int> unique__I__(std::vector<int> items) {
    std::sort(items.begin(), items.end());
    items.erase(std::unique(items.begin(), items.end()), items.end());
    return items;
}

""",
    """double totalPrices__I__(const std::vector<double>& values, double scale = 1.0) {
    double total = 0.0;
    for (double value : values) {
        if (value > 0.0) total += value * scale;
    }
    return std::round(total * 100.0) / 100.0;
}

""",
]


def _cpp(lo: int, hi: int) -> str:
    if hi <= 300:
        prefix = "#include <iostream>\nusing namespace std;\n\n"
        footer = '\nint main() {\n    cout << "ready" << endl;\n    return 0;\n}\n'
        return _assemble(prefix, CPP_BLOCKS[:1] + [
            """int clamp__I__(int n, int low, int high) {
    return max(low, min(n, high));
}

"""
        ], footer, lo, hi, "// ")
    prefix = ("// Small utility collection for daily typing practice.\n"
              "#include <algorithm>\n#include <cmath>\n#include <iostream>\n"
              "#include <string>\n#include <vector>\n\nusing namespace std;\n\n")
    footer = '\nint main() {\n    cout << "practice ready" << endl;\n    return 0;\n}\n'
    return _assemble(prefix, CPP_BLOCKS, footer, lo, hi, "// ")


JAVA_BLOCKS = [
    """static boolean isEven__I__(int n) {
    return n % 2 == 0;
}

""",
    """static int clamp__I__(int n, int low, int high) {
    return Math.max(low, Math.min(n, high));
}

""",
    """static int square__I__(int n) {
    return n * n;
}

""",
    """static double average__I__(double[] values) {
    if (values.length == 0) return 0.0;
    double total = 0.0;
    for (double value : values) total += value;
    return total / values.length;
}

""",
    """static String mask__I__(String text) {
    if (text.length() <= 4) return text;
    return "*".repeat(text.length() - 4) + text.substring(text.length() - 4);
}

""",
    """static int largest__I__(int[] values) {
    int best = Integer.MIN_VALUE;
    for (int value : values) best = Math.max(best, value);
    return best;
}

""",
    """static double totalPrices__I__(double[] values, double scale) {
    double total = 0.0;
    for (double value : values) {
        if (value > 0.0) total += value * scale;
    }
    return Math.round(total * 100.0) / 100.0;
}

""",
]


def _java(lo: int, hi: int) -> str:
    if hi <= 300:
        prefix = ("public final class TypingPractice {\n"
                  "    private TypingPractice() {}\n\n")
        footer = "}\n"
        return _assemble(prefix, JAVA_BLOCKS[:3], "\n" + footer, lo, hi, "// ",
                         indent="    ", indent_blocks=True)
    prefix = ("// Small utility collection for daily typing practice.\n"
              "public final class TypingPractice {\n"
              "    private TypingPractice() {}\n\n")
    footer = ('    public static void main(String[] args) {\n'
              '        System.out.println("practice ready");\n'
              '    }\n}\n')
    # Java 方法必须位于类内部；填充注释也缩进到类内。
    return _assemble(prefix + "\n", JAVA_BLOCKS, "\n" + footer, lo, hi, "// ",
                     indent="    ", indent_blocks=True)


_BUILDERS = {
    "Python": _python,
    "JavaScript": _javascript,
    "C++": _cpp,
    "Java": _java,
}


def builtin_samples() -> list[Sample]:
    samples: list[Sample] = []
    for language in LANGUAGES:
        builder = _BUILDERS[language]
        for slot, (lo, hi) in SLOT_RANGES.items():
            # 文件末尾的排版换行不属于需要练习的源码字符。
            text = builder(lo, hi).rstrip("\n")
            samples.append(Sample(
                id=f"builtin:{language}:{slot}",
                title=f"{language} · {SLOT_TITLES[slot]}",
                language=language,
                slot=slot,
                text=text,
                builtin=True,
            ))
    return samples


def builtin_routes() -> list[RouteSpec]:
    a = StageSpec("A", (PartSpec("A", "A"),))
    b = StageSpec("B", (PartSpec("B", "B"),))
    b12 = StageSpec("B1·B2", (PartSpec("B1", "B1"), PartSpec("B2", "B2")))
    c = StageSpec("C", (PartSpec("C", "C"),))
    c12 = StageSpec("C1·C2", (PartSpec("C1", "C1"), PartSpec("C2", "C2")), "event1")
    d_long = StageSpec("D1", (PartSpec("D1", "D1"),), "event2", "D2")
    d12 = StageSpec("D1·D2", (PartSpec("D1", "D1_two"), PartSpec("D2", "D2_two")))
    d12_event = StageSpec("D1·D2", (PartSpec("D1", "D1_two"), PartSpec("D2", "D2_two")),
                          "event3", "D3")
    e = StageSpec("E", (PartSpec("E", "E"),))
    return [
        RouteSpec("preset1", "难度① · 单段进阶", "A → B → C", (a, b, c), True),
        RouteSpec("preset2", "难度② · 双段挑战", "A → B1·B2 → C1·C2", (a, b12, c12), True),
        RouteSpec("preset3", "难度③ · 长程事件", "A → B1·B2 → C1·C2 → D1", (a, b12, c12, d_long), True),
        RouteSpec("preset4", "难度④ · 综合冲刺", "A → B1·B2 → C → D1·D2 → E",
                  (a, b12, c, d12, e), True),
        RouteSpec("preset5", "难度⑤ · 替换试炼", "A → B1·B2 → C → D1·D2",
                  (a, b12, c, d12_event), True),
    ]


def routes_from_rows(rows: Iterable[object]) -> list[RouteSpec]:
    """把存储层的自定义路线记录转成 RouteSpec。"""
    routes: list[RouteSpec] = []
    for row in rows:
        stages: list[StageSpec] = []
        for raw in row.stages:
            parts = tuple(PartSpec(str(x["label"]), str(x["slot"])) for x in raw["parts"])
            stages.append(StageSpec(str(raw["name"]), parts, raw.get("event"),
                                    raw.get("replacement_slot")))
        routes.append(RouteSpec(row.id, row.name, "自定义路线", tuple(stages), False))
    return routes


@dataclass
class ContentBook:
    builtins: list[Sample]
    routes: list[RouteSpec]
    custom: list[Sample]

    def all_samples(self) -> list[Sample]:
        return self.builtins + self.custom

    def available_languages(self) -> list[str]:
        result = list(LANGUAGES)
        for sample in self.custom:
            if sample.language not in result:
                result.append(sample.language)
        return result

    def pick(self, language: str, slot: str) -> Sample | None:
        # 用户自建内容优先于内置示例，便于覆盖示例而不删除内置数据。
        for sample in reversed(self.custom):
            if sample.language == language and sample.slot == slot:
                return sample
        for sample in self.builtins:
            if sample.language == language and sample.slot == slot:
                return sample
        return None

    def route_samples(self, route: RouteSpec, language: str) -> list[Sample] | None:
        picked: list[Sample] = []
        for stage in route.stages:
            for part in stage.parts:
                sample = self.pick(language, part.slot)
                if sample is None:
                    return None
                picked.append(sample)
            if stage.event == "event2":
                if self.pick(language, stage.replacement_slot or "D2") is None:
                    return None
            if stage.event == "event3":
                if self.pick(language, stage.replacement_slot or "D3") is None:
                    return None
        return picked
