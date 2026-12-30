"""Locate existing JSONC value spans for lossless edits, not Core conformance."""
import json
import re

TOKEN = re.compile(r'\s+|//[^\r\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\\x00-\x1f])*"|'
                   r'-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?|true|false|null|[{}\[\]:,]')


def read_spans(text):
    """Return parsed values and exact character spans of scalar leaves."""
    tokens = []
    pos = 0
    while pos < len(text):
        match = TOKEN.match(text, pos)
        if not match:
            raise ValueError("Unsupported JSONC token in editable document.")
        value = match.group()
        if not (value.isspace() or value.startswith(("//", "/*"))):
            tokens.append((value, match.start(), match.end()))
        pos = match.end()
    spans = {}
    i = 0

    def take(expected=None):
        nonlocal i
        if i >= len(tokens):
            raise ValueError("Incomplete JSONC document.")
        token = tokens[i]
        if expected is not None and token[0] != expected:
            raise ValueError("Unexpected JSONC token.")
        i += 1
        return token

    def peek():
        return tokens[i][0] if i < len(tokens) else None

    def parse(path=(), depth=0):
        if depth > 64:
            raise ValueError("JSONC nesting limit exceeded.")
        token, start, end = take()
        if token == "{":
            obj = {}
            if peek() == "}":
                take("}")
                return obj
            while True:
                key_token, _, _ = take()
                if not key_token.startswith('"'):
                    raise ValueError("Expected object key.")
                key = json.loads(key_token)
                if key in obj:
                    raise ValueError("Duplicate JSONC key; editing refused.")
                take(":")
                obj[key] = parse(path + (key,), depth + 1)
                if peek() == "}":
                    take("}")
                    return obj
                take(",")
        if token == "[":
            seq = []
            if peek() == "]":
                take("]")
                return seq
            while True:
                seq.append(parse(path + (len(seq),), depth + 1))
                if peek() == "]":
                    take("]")
                    return seq
                take(",")
        if token in ("}", "]", ":", ","):
            raise ValueError("Expected scalar value.")
        value = json.loads(token)
        spans[path] = (start, end, value)
        return value

    value = parse()
    if i != len(tokens) or not isinstance(value, dict):
        raise ValueError("Expected one JSONC object.")
    return value, spans


def replace_values(raw, replacements):
    text = raw.decode("utf-8")
    _, spans = read_spans(text)
    edits = []
    for path, value in replacements.items():
        if path not in spans:
            raise ValueError("Editable field is missing.")
        start, end, old = spans[path]
        if old != value:
            edits.append((start, end, json.dumps(value, ensure_ascii=False, allow_nan=False)))
    for start, end, replacement in sorted(edits, reverse=True):
        text = text[:start] + replacement + text[end:]
    return text.encode("utf-8")
