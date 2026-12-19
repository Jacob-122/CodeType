"""按语言默认深色主题给每个字符分配颜色。"""
from __future__ import annotations

from functools import lru_cache

from pygments import lex
from pygments.lexers import get_lexer_by_name
from pygments.token import Comment, Keyword, Name, Number, Operator, Punctuation, String, Token


LEXERS = {
    "Python": "python",
    "JavaScript": "javascript",
    "TypeScript": "typescript",
    "C++": "cpp",
    "Java": "java",
    "Go": "go",
    "Rust": "rust",
}


def _palette(language: str) -> dict[str, str]:
    common = {
        "text": "#D7DEE8",
        "comment": "#6A9955",
        "string": "#CE9178",
        "number": "#B5CEA8",
        "keyword": "#569CD6",
        "function": "#DCDCAA",
        "class": "#4EC9B0",
        "builtin": "#4EC9B0",
        "operator": "#D4D4D4",
        "punctuation": "#D4D4D4",
        "decorator": "#DCDCAA",
    }
    if language == "Python":
        common.update(keyword="#C586C0", builtin="#DCDCAA", number="#B5CEA8")
    elif language in ("JavaScript", "TypeScript"):
        common.update({"keyword": "#569CD6", "function": "#DCDCAA", "class": "#4EC9B0"})
        if language == "TypeScript":
            common.update({"class": "#4EC9B0", "builtin": "#DCDCAA"})
    elif language == "C++":
        common.update(keyword="#569CD6", builtin="#4EC9B0", comment="#6A9955")
    elif language == "Java":
        common.update({
            "keyword": "#CC7832", "comment": "#7A7E85", "string": "#6A8759",
            "number": "#6897BB", "function": "#FFC66D", "class": "#FFC66D",
            "builtin": "#8888C6", "decorator": "#BBB529", "operator": "#A9B7C6",
            "punctuation": "#A9B7C6", "text": "#A9B7C6",
        })
    elif language == "Go":
        common.update(keyword="#FF7F50", function="#DCDCAA", comment="#6A9955")
    elif language == "Rust":
        common.update({"keyword": "#FFC66D", "function": "#DCDCAA", "string": "#CE9178"})
    return common


def _category(ttype, top) -> str:
    if ttype in Comment:
        return "comment"
    if ttype in String:
        return "string"
    if ttype in Number:
        return "number"
    if ttype in Keyword:
        return "keyword"
    if ttype in Name.Function or ttype in Name.Function.Magic:
        return "function"
    if ttype in Name.Class or ttype in Name.Namespace or ttype in Name.Exception:
        return "class"
    if ttype in Name.Builtin or ttype in Name.Builtin.Pseudo:
        return "builtin"
    if ttype in Name.Decorator:
        return "decorator"
    if ttype in Operator:
        return "operator"
    if ttype in Punctuation:
        return "punctuation"
    if ttype in Name:
        return "text"
    if ttype in Token:
        return "text"
    return "text"


@lru_cache(maxsize=96)
def token_colors(text: str, language: str) -> tuple[str, ...]:
    palette = _palette(language)
    fallback = palette["text"]
    colors: list[str] = []
    alias = LEXERS.get(language)
    if alias is None:
        return tuple(fallback for _ in text)
    try:
        lexer = get_lexer_by_name(alias, stripnl=False, ensurenl=False)
        for ttype, value in lex(text, lexer):
            colors.extend(palette[_category(ttype, ttype)] for _ in value)
    except Exception:
        return tuple(fallback for _ in text)
    if len(colors) < len(text):
        colors.extend(fallback for _ in range(len(text) - len(colors)))
    return tuple(colors[: len(text)])
