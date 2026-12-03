"""Port of upstream dotenv parsing, shared by the dotenv commands."""

from __future__ import annotations

import os

# Compiled on first use so importing the parser stays cheap.
_LINE_PATTERN = r"""
    \A
    \s*
    (?:
      |
      \#.*
      |
      (?:export\s+)?
      ([\w\.]+)
      (?:\s*=\s*|:\s+?)
      (
        '(?:\\.|[^'])*'
        |
        "(?:\\.|[^"])*"
        |
        [^\s\#\n]+
      )?
      \s*
      (?:\#.*)?
    )
    \Z
    """

_LINE_RE = None


def line_re():
    global _LINE_RE
    if _LINE_RE is None:
        import re

        _LINE_RE = re.compile(_LINE_PATTERN, re.VERBOSE)
    return _LINE_RE


def dotenv_parse(data: str) -> dict[str, str]:
    import re

    result: dict[str, str] = {}
    pattern = line_re()
    lines = re.split(r"[\r\n]+", data)
    in_multiline = False
    multiline_value = ""
    quote_char = ""

    for line in lines:
        if in_multiline:
            multiline_value += "\n" + line
            if line.rstrip().endswith(quote_char):
                match = pattern.match(multiline_value)
                if match and len(match.groups()) >= 2 and match.group(1) and match.group(2):
                    parse_dotenv_value(match.group(1), match.group(2), result)
                in_multiline = False
            continue

        trimmed = line.lstrip(" \t")
        if not trimmed.startswith("#") and ("=" in line or ":" in line):
            sep_index = min(
                (index for index in (line.find("="), line.find(":")) if index >= 0),
                default=-1,
            )
            if 0 < sep_index < len(line) - 1:
                after_sep = line[sep_index + 1 :]
                trimmed_after = after_sep.lstrip(" \t")
                if trimmed_after and trimmed_after[0] in "\"'":
                    if dotenv_unclosed_quote(trimmed_after):
                        quote_char = trimmed_after[0]
                        in_multiline = True
                        multiline_value = line
                        continue

        match = pattern.match(line)
        if not match:
            raise DirenvError(f"invalid line: {line}")
        if not match.group(1):
            continue
        parse_dotenv_value(match.group(1), match.group(2) or "", result)

    if in_multiline:
        raise DirenvError("unclosed quoted value in .env file")
    return result


def dotenv_unclosed_quote(value: str) -> bool:
    quote = value[0]
    i = 1
    while i < len(value):
        char = value[i]
        if char == "\\":
            if i + 1 < len(value) and value[i + 1] == quote:
                i += 2
                continue
        elif char == quote:
            return False
        i += 1
    return True


def parse_dotenv_value(key: str, value: str, dotenv: dict[str, str]) -> None:
    import re

    if len(value) <= 1:
        dotenv[key] = value
        return

    single_quoted = False
    if value[0] == "'" and value[-1] == "'":
        single_quoted = True
        value = value[1:-1]
    elif value[0] == '"' and value[-1] == '"':
        value = value[1:-1]
        value = value.replace("\\n", "\n").replace("\\r", "\r")
        value = re.sub(r"\\([^$])", r"\1", value)

    if not single_quoted:
        value = dotenv_expand_env(value, dotenv)

    dotenv[key] = value


def dotenv_expand_env(value: str, dotenv: dict[str, str]) -> str:
    def expander(text: str) -> str:
        env_key, default, has_default = split_key_and_default(text, ":-")
        if env_key in dotenv:
            return dotenv[env_key]
        env_value = os.environ.get(env_key, "")
        if not env_value and has_default:
            return default
        return env_value

    out = []
    while True:
        index = value.find("\\$")
        if index < 0:
            break
        out.append(os_expand(value[:index], expander))
        out.append("$")
        value = value[index + 2 :]
    out.append(os_expand(value, expander))
    return "".join(out)


def split_key_and_default(value: str, sep: str):
    before, found, after = value.partition(sep)
    if not found:
        return value, "", False
    return before, after, True


def os_expand(value: str, mapping) -> str:
    out = []
    i = 0
    while i < len(value):
        char = value[i]
        if char != "$":
            out.append(char)
            i += 1
            continue
        if i + 1 >= len(value):
            out.append("$")
            break
        if value[i + 1] == "{":
            end = value.find("}", i + 2)
            if end < 0:
                out.append("$")
                i += 1
                continue
            out.append(mapping(value[i + 2 : end]))
            i = end + 1
            continue
        j = i + 1
        while j < len(value) and (value[j].isalnum() or value[j] == "_"):
            j += 1
        if j == i + 1:
            out.append("$")
            i += 1
        else:
            out.append(mapping(value[i + 1 : j]))
            i = j
    return "".join(out)
