"""Comment removal and the `tva-ignore` escape hatch."""
import ast
import io
import re
import tokenize

_C_LIKE = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".go", ".java", ".rs", ".c", ".h",
           ".cpp", ".cc", ".cs", ".swift", ".kt", ".scala", ".php", ".scss")
_HASH = (".sh", ".yml", ".yaml", ".rb", ".toml")
_DASH = (".sql", ".lua", ".hs")

_STRING = r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|`(?:\\.|[^`\\])*`'
_PATTERNS = {
    "css": re.compile(_STRING + r"|/\*.*?\*/", re.S),
    "c": re.compile(_STRING + r"|//[^\n]*|/\*.*?\*/", re.S),
    "hash": re.compile(_STRING + r"|#[^\n]*"),
    "dash": re.compile(_STRING + r"|--[^\n]*"),
}
_COMMENT_STARTS = ("//", "/*", "#", "--")


def strip_comments(source: str, path: str) -> str:
    """The source with comments (and Python docstrings) blanked. Line numbers stay."""
    if path.endswith(".py"):
        return _strip_python(source)
    for family, endings in (("css", (".css",)), ("c", _C_LIKE), ("hash", _HASH), ("dash", _DASH)):
        if path.endswith(endings):
            return _PATTERNS[family].sub(
                lambda m: re.sub(r"[^\n]", " ", m[0]) if m[0].startswith(_COMMENT_STARTS) else m[0],
                source)
    return source


def _strip_python(source: str) -> str:
    lines = source.split("\n")
    try:
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            if token.type == tokenize.COMMENT:
                row, column = token.start
                lines[row - 1] = lines[row - 1][:column]
    except (tokenize.TokenError, SyntaxError):
        pass  # keep the lines it could not classify
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return "\n".join(lines)
    for node in ast.walk(tree):
        value = node.value if isinstance(node, ast.Expr) else None
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            _blank(lines, node)
    return "\n".join(lines)


def _blank(lines: "list[str]", node: ast.AST) -> None:
    for row in range(node.lineno - 1, node.end_lineno):
        data = lines[row].encode("utf-8")  # ast columns are byte offsets
        start = node.col_offset if row == node.lineno - 1 else 0
        end = node.end_col_offset if row == node.end_lineno - 1 else len(data)
        lines[row] = (data[:start] + data[end:]).decode("utf-8", "replace")


def ignored(lines: "list[str]", line: int, rule_id: str) -> bool:
    """`tva-ignore: <rule>` on the line or the one above; anywhere when line is 0."""
    near = lines if line == 0 else lines[max(line - 2, 0):line]
    marker = re.compile(r"tva-ignore:\s*" + re.escape(rule_id) + r"(?![\w-])")
    return any(marker.search(text) for text in near)
