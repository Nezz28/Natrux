"""Mini-traducteur AutoHotkey v2 → Python.

Il couvre le sous-ensemble utilisé par les trajets (paths/) et motifs (patterns/) de
Natro Macro : nm_Walk/Walk, send, Sleep/HyperSleep, if/else, loop, for, switch,
fonctions locales (ex. Jump), concaténation implicite de chaînes, etc.

Le code généré reçoit un objet contexte `_c` qui fournit les fonctions (walk, send…)
et les variables (FwdKey, HiveSlot, size, reps…). AHK ne distingue pas la casse :
tous les noms sont passés en minuscules.
"""
import re

TOKEN_RE = re.compile(r'''
    (?P<ws>[ \t]+)
  | (?P<str>"(?:[^"`]|`.)*"|'(?:[^'`]|`.)*')
  | (?P<num>0x[0-9a-fA-F]+|\d+\.\d*|\.\d+|\d+)
  | (?P<id>[A-Za-z_][A-Za-z0-9_]*)
  | (?P<op>:=|\+=|-=|\*=|/=|\.=|==|!=|<>|<=|>=|&&|\|\||//|\*\*|[-+*/<>=!?:(),\[\].&%])
''', re.VERBOSE)

FUNCS = {
    "walk": "_c.walk", "nm_walk": "_c.nm_walk",
    "send": "_c.send", "sendinput": "_c.send", "sendevent": "_c.send_event", "sendplay": "_c.send",
    "hypersleep": "_c.sleep", "sleep": "_c.sleep",
    "nm_gotoramp": "_c.nm_gotoramp", "nm_gotocannon": "_c.nm_gotocannon", "nm_reset": "_c.nm_reset",
    "nm_enterblueportal": "_c.nm_enterblueportal",
    "setkeydelay": "_c.setkeydelay",
    "max": "max", "min": "min", "abs": "abs",
    "sqrt": "_c.sqrt", "mod": "_c.mod", "round": "_c.round", "floor": "_c.floor", "ceil": "_c.ceil",
    "integer": "int", "float": "float", "string": "str",
}
KEYWORDS = {"and": " and ", "or": " or ", "not": " not ", "true": "True", "false": "False", "in": " in "}
OPERAND_END = {"str", "num", "id", ")", "]"}


class AhkError(Exception):
    pass


# Seules fonctions Python accessibles aux scripts traduits (sécurité : un fichier .ahk
# ne peut appeler que les actions de la macro, jamais le reste de Python).
SAFE_BUILTINS = {"range": range, "int": int, "float": float, "str": str, "max": max,
                 "min": min, "abs": abs, "round": round, "len": len}


def _check_ident(ident):
    if ident.startswith("_"):
        raise AhkError(f"forbidden name in script: {ident}")


# ---------------------------------------------------------------- lecture
def strip_comment(line):
    out, quote = [], None
    for i, ch in enumerate(line):
        if quote:
            out.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
        elif ch == ";" and (i == 0 or line[i - 1] in " \t"):
            break
        out.append(ch)
    return "".join(out).rstrip()


def split_braces(line):
    """Sépare les { } hors chaînes : 'if (x) {' -> ['if (x)', '{']."""
    segs, cur, quote, depth = [], [], None, 0
    for ch in line:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
            cur.append(ch)
        elif ch in "([":
            depth += 1
            cur.append(ch)
        elif ch in ")]":
            depth -= 1
            cur.append(ch)
        elif ch in "{}" and depth == 0:
            if "".join(cur).strip():
                segs.append("".join(cur).strip())
            segs.append(ch)
            cur = []
        else:
            cur.append(ch)
    if "".join(cur).strip():
        segs.append("".join(cur).strip())
    return segs


def tokenize(text):
    toks, pos = [], 0
    while pos < len(text):
        m = TOKEN_RE.match(text, pos)
        if not m:
            raise AhkError(f"unexpected character: {text[pos:pos + 20]!r}")
        kind = m.lastgroup
        val = m.group()
        if kind == "op" and val in "()[],":
            kind = val
        toks.append((kind, val))
        pos = m.end()
    return toks


def split_top(toks, sep=","):
    parts, cur, depth = [], [], 0
    for t in toks:
        if t[0] in "([":
            depth += 1
        elif t[0] in ")]":
            depth -= 1
        if t[0] == sep and depth == 0:
            parts.append(cur)
            cur = []
        else:
            cur.append(t)
    parts.append(cur)
    return parts


def _strip_ws(toks):
    while toks and toks[0][0] == "ws":
        toks = toks[1:]
    while toks and toks[-1][0] == "ws":
        toks = toks[:-1]
    return toks


# ---------------------------------------------------------------- traduction
class Translator:
    def __init__(self, locals_, funcs_local):
        self.locals = locals_            # noms locaux (minuscules)
        self.funcs_local = funcs_local   # fonctions définies dans le fichier
        self.loop_vars = []              # pile des variables A_Index

    def name(self, ident):
        _check_ident(ident)
        low = ident.lower()
        if low == "a_index":
            if not self.loop_vars:
                raise AhkError("A_Index outside a loop")
            return self.loop_vars[-1]
        if low in KEYWORDS:
            return KEYWORDS[low].strip()
        if low in self.locals:
            return "l_" + low
        return "_c." + low

    def func(self, ident):
        _check_ident(ident)
        low = ident.lower()
        if low in self.funcs_local:
            return "l_" + low
        return FUNCS.get(low, "_c." + low)

    def expr(self, toks):
        tern = self._ternary(toks)
        if tern is not None:
            return tern
        sig, ws = [], False
        for kind, val in toks:
            if kind == "ws":
                ws = True
                continue
            sig.append((kind, val, ws))
            ws = False
        out, concat, i, n = [], False, 0, len(sig)
        while i < n:
            kind, val, ws_before = sig[i]
            prev = sig[i - 1] if i else None
            if (prev is not None and prev[0] in OPERAND_END and kind in ("str", "num", "id", "(") and ws_before
                    and not (prev[0] == "id" and prev[1].lower() in KEYWORDS)
                    and not (kind == "id" and val.lower() in KEYWORDS)):
                out.append(" + ")      # concaténation implicite AHK
                concat = True
            if kind in ("(", "["):
                # l'intérieur est traduit à part : « f(a ? b : c) », « (a, b) » (suite d'expressions)
                depth, j = 1, i + 1
                while j < n and depth:
                    depth += (sig[j][0] in ("(", "[")) - (sig[j][0] in (")", "]"))
                    j += 1
                if depth:
                    raise AhkError(f"missing {')' if kind == '(' else ']'}")
                inner = []
                for k2, v2, w2 in sig[i + 1:j - 1]:
                    inner += ([("ws", " ")] if w2 else []) + [(k2, v2)]
                args = [self.expr(_strip_ws(a)) for a in split_top(inner) if _strip_ws(a)]
                call = kind == "(" and prev is not None and prev[0] == "id" and not ws_before
                out.append(val + ", ".join(args) + sig[j - 1][1])
                if kind == "(" and len(args) > 1 and not call:
                    out.append("[-1]")         # AHK garde la valeur de la dernière
                i = j
                continue
            if kind == "str":
                body = val[1:-1].replace("`n", "\n").replace("`t", "\t").replace('`"', '"').replace("``", "`")
                out.append(repr(body))
            elif kind == "num":
                out.append(val)
            elif kind == "id":
                low = val.lower()
                nxt = sig[i + 1] if i + 1 < n else None
                nxt2 = sig[i + 2] if i + 2 < n else None
                if nxt and nxt[0] == "(" and not nxt[2] and low not in KEYWORDS:
                    out.append(self.func(val))
                elif nxt and nxt[1] == "*" and (nxt2 is None or nxt2[0] in (")", ",")):
                    out.append("*" + self.name(val))
                    i += 1
                else:
                    out.append(self.name(val))
            elif kind == "op":
                mapping = {"&&": " and ", "||": " or ", "!": " not ", "=": " == ", "<>": " != "}
                if val in mapping:
                    out.append(mapping[val])
                elif val == "." and ws_before and i + 1 < n and sig[i + 1][2]:
                    out.append(" + ")          # « a . b » : concaténation explicite
                    concat = True
                elif val in ("?", ":", ":=", ".", "&", ".="):
                    raise AhkError(f"unsupported operator: {val}")
                else:
                    out.append(f" {val} ")
            else:
                out.append(val)
            i += 1
        code = "".join(out)
        if concat:
            parts = self._split_plus_top(code)
            code = " + ".join(f"_c.s({p.strip()})" for p in parts)
        return code

    def _ternary(self, toks):
        """« cond ? a : b » (hors parenthèses), ou None."""
        depth, q, nested = 0, None, 0
        for i, (kind, val) in enumerate(toks):
            if kind in "([":
                depth += 1
            elif kind in ")]":
                depth -= 1
            elif kind == "op" and depth == 0 and val == "?":
                if q is None:
                    q = i
                else:
                    nested += 1
            elif kind == "op" and depth == 0 and val == ":" and q is not None:
                if nested:
                    nested -= 1
                    continue
                return (f"(({self.expr(_strip_ws(toks[q + 1:i]))}) if ({self.expr(_strip_ws(toks[:q]))}) "
                        f"else ({self.expr(_strip_ws(toks[i + 1:]))}))")
        return None

    @staticmethod
    def _split_plus_top(code):
        parts, cur, depth, quote = [], [], 0, None
        i = 0
        while i < len(code):
            ch = code[i]
            if quote:
                cur.append(ch)
                if ch == "\\":
                    cur.append(code[i + 1])
                    i += 2
                    continue
                if ch == quote:
                    quote = None
            elif ch in "\"'":
                quote = ch
                cur.append(ch)
            elif ch in "([":
                depth += 1
                cur.append(ch)
            elif ch in ")]":
                depth -= 1
                cur.append(ch)
            elif code.startswith(" + ", i) and depth == 0:
                parts.append("".join(cur))
                cur = []
                i += 3
                continue
            else:
                cur.append(ch)
            i += 1
        parts.append("".join(cur))
        return parts

    # ------------------------------------------------ instructions simples
    def simple(self, text):
        m = re.match(r'DllCall\("GetSystemTimeAsFileTime",\s*"int64p",\s*&(\w+)\s*:=\s*0\)$', text)
        if m:
            return [f"{self.name(m.group(1))} = _c.filetime()"]
        toks = tokenize(text)
        sig = [t for t in toks if t[0] != "ws"]
        if not sig:
            return []
        first = sig[0]
        low = first[1].lower() if first[0] == "id" else ""
        if low in ("break", "continue"):
            return [low]
        if low == "return":
            rest = _strip_ws(toks[toks.index(first) + 1:])
            return ["return " + self.expr(rest) if rest else "return"]
        # appel ou affectation multiples séparés par des virgules
        if first[0] == "id" and len(sig) > 1 and (sig[1][0] == "(" or sig[1][1] in (":=", "+=", "-=", "*=", "/=")):
            lines = []
            for part in split_top(toks):
                part = _strip_ws(part)
                if part:
                    lines += self._one(part)
            return lines
        # syntaxe « commande » : Sleep 500 / send "{...}" / SetKeyDelay 5
        if first[0] == "id" and len(toks) > 1 and toks[1][0] == "ws":
            args = split_top(_strip_ws(toks[2:]))
            args = [self.expr(a) for a in args if _strip_ws(a)]
            return [f"{self.func(first[1])}({', '.join(args)})"]
        return self._one(toks)

    def _one(self, toks):
        sig = [t for t in toks if t[0] != "ws"]
        if len(sig) > 2 and sig[0][0] == "id" and sig[1][1] in (":=", "+=", "-=", "*=", "/="):
            idx = toks.index(sig[1])
            target = self.name(sig[0][1])
            op = "=" if sig[1][1] == ":=" else sig[1][1]
            return [f"{target} {op} {self.expr(toks[idx + 1:])}"]
        return [self.expr(toks)]


# ---------------------------------------------------------------- structure
HEAD_IF = re.compile(r"^(else\s+)?if\b\s*(.*)$", re.I)
HEAD_ELSE = re.compile(r"^else$", re.I)
HEAD_LOOP = re.compile(r"^loop\b\s*(.*)$", re.I)
HEAD_WHILE = re.compile(r"^while\b\s*(.*)$", re.I)
HEAD_FOR = re.compile(r"^for\s+(\w+)(?:\s*,\s*(\w+))?\s+in\s+(.+)$", re.I)
HEAD_SWITCH = re.compile(r"^switch\b\s*(.*)$", re.I)
HEAD_CASE = re.compile(r"^case\s+(.+?):\s*(.*)$", re.I)
HEAD_DEFAULT = re.compile(r"^default\s*:\s*(.*)$", re.I)
HEAD_ARROW = re.compile(r"^([A-Za-z_]\w*)\(([^()]*)\)\s*=>\s*(.+)$")
BLOCK_COMMENT = re.compile(r"^[ \t]*/\*.*?(?:\*/|\Z)", re.S | re.M)
HEAD_DEF = re.compile(r"^(?!(?:if|while|for|switch|loop|return|else|until)\b)([A-Za-z_]\w*)\(([^()]*)\)$", re.I)


def segments(source):
    segs = []
    for raw in BLOCK_COMMENT.sub("", source.replace("﻿", "")).splitlines():
        line = strip_comment(raw.replace("﻿", "")).strip()
        line = re.sub(r"^(?:local|global)\s+(?=\w+\s*:=)", "", line, flags=re.I)
        if line:
            segs += split_braces(line)
    return segs


def _collect_names(segs):
    locals_, funcs = set(), set()
    for i, s in enumerate(segs):
        m = HEAD_ARROW.match(s)
        if m is None:
            m = HEAD_DEF.match(s)
            if m and not (i + 1 < len(segs) and segs[i + 1] == "{"):
                m = None
        if m and m.group(1).lower() not in FUNCS:
            funcs.add(m.group(1).lower())
            for p in m.group(2).split(","):
                p = p.split(":=")[0].strip().rstrip("*").strip()
                if p:
                    locals_.add(p.lower())
        for m2 in re.finditer(r"([A-Za-z_]\w*)\s*(?::=|\+=|-=|\*=|/=)", s):
            locals_.add(m2.group(1).lower())
        for m3 in re.finditer(r"&(\w+)\s*:=", s):
            locals_.add(m3.group(1).lower())
        m4 = HEAD_FOR.match(s)
        if m4:
            locals_.add(m4.group(1).lower())
            if m4.group(2):
                locals_.add(m4.group(2).lower())
    return locals_, funcs


class Builder:
    def __init__(self, segs):
        self.segs = segs
        locals_, funcs = _collect_names(segs)
        self.tr = Translator(locals_, funcs)
        self.defs = []
        self.sw = 0
        self.loops = 0

    def block(self, i, ind, closing):
        lines = []
        while i < len(self.segs):
            if self.segs[i] == "}":
                if closing:
                    return lines, i + 1
                raise AhkError("extra }")
            sub, i = self.statement(i, ind)
            lines += sub
        if closing:
            raise AhkError("unclosed {")
        return lines, i

    def body(self, i, ind):
        if i < len(self.segs) and self.segs[i] == "{":
            lines, i = self.block(i + 1, ind, True)
        else:
            lines, i = self.statement(i, ind)
        return (lines or ["    " * ind + "pass"]), i

    def params(self, text):
        out = []
        for part in split_top(tokenize(text)):
            part = _strip_ws(part)
            if not part:
                continue
            if part[0][0] != "id":
                raise AhkError(f"unsupported function parameter: {part[0][1]}")
            _check_ident(part[0][1])
            name, rest = "l_" + part[0][1].lower(), _strip_ws(part[1:])
            if not rest:
                out.append(name)
            elif rest == [("op", "*")]:
                out.append("*" + name)
            elif rest[0] == ("op", ":="):
                out.append(f"{name}={self.tr.expr(_strip_ws(rest[1:]))}")
            else:
                raise AhkError("unsupported function parameter")
        return ", ".join(out)

    @staticmethod
    def _cond(text):
        return text.strip()

    def statement(self, i, ind):
        s = self.segs[i]
        pad = "    " * ind
        if s == "{":
            return self.block(i + 1, ind, True)
        m = HEAD_ARROW.match(s)
        if m and m.group(1).lower() not in FUNCS:      # f(x) => expression
            self.defs.append([f"def l_{m.group(1).lower()}({self.params(m.group(2))}):",
                              "    return " + self.tr.expr(tokenize(m.group(3)))])
            return [], i + 1
        m = HEAD_DEF.match(s)
        if m and i + 1 < len(self.segs) and self.segs[i + 1] == "{" and m.group(1).lower() not in FUNCS:
            saved = self.tr.loop_vars
            self.tr.loop_vars = []
            body, j = self.block(i + 2, 1, True)
            self.tr.loop_vars = saved
            self.defs.append([f"def l_{m.group(1).lower()}({self.params(m.group(2))}):"] + (body or ["    pass"]))
            return [], j
        m = HEAD_IF.match(s)
        if m and not re.match(r"^if\w", s, re.I):
            kw = "elif" if m.group(1) else "if"
            cond = self.tr.expr(tokenize(m.group(2)))
            body, j = self.body(i + 1, ind + 1)
            return [f"{pad}{kw} {cond}:"] + body, j
        if HEAD_ELSE.match(s):
            body, j = self.body(i + 1, ind + 1)
            return [f"{pad}else:"] + body, j
        m = HEAD_LOOP.match(s)
        if m and not re.match(r"^loop\w", s, re.I):
            self.loops += 1
            var = f"a_index_{self.loops}"
            count = m.group(1).strip()
            self.tr.loop_vars.append(var)
            body, j = self.body(i + 1, ind + 1)
            self.tr.loop_vars.pop()
            if count:
                head = f"{pad}for {var} in _c.times({self.tr.expr(tokenize(count))}):"
            else:
                head = f"{pad}for {var} in _c.count():"
            return [head] + body, j
        m = HEAD_WHILE.match(s)
        if m:
            self.loops += 1
            var = f"a_index_{self.loops}"
            self.tr.loop_vars.append(var)
            cond = self.tr.expr(tokenize(m.group(1)))
            body, j = self.body(i + 1, ind + 1)
            self.tr.loop_vars.pop()
            return [f"{pad}for {var} in _c.count():", f"{pad}    if not ({cond}):", f"{pad}        break"] + body, j
        m = HEAD_FOR.match(s)
        if m:
            target = self.tr.name(m.group(1))
            if m.group(2):
                target = f"{target}, {self.tr.name(m.group(2))}"
            body, j = self.body(i + 1, ind + 1)
            return [f"{pad}for {target} in _c.iterate({self.tr.expr(tokenize(m.group(3)))}):"] + body, j
        m = HEAD_SWITCH.match(s)
        if m:
            return self.switch(m.group(1), i + 1, ind)
        return [pad + line for line in self.tr.simple(s)], i + 1

    def switch(self, subject, i, ind):
        pad = "    " * ind
        self.sw += 1
        var = f"_sw{self.sw}"
        lines = [f"{pad}{var} = {self.tr.expr(tokenize(subject))}"]
        if self.segs[i] != "{":
            raise AhkError("switch without {")
        i += 1
        first = True
        current = None
        while True:
            s = self.segs[i]
            if s == "}":
                i += 1
                break
            mc, md = HEAD_CASE.match(s), HEAD_DEFAULT.match(s)
            if mc or md:
                if current is not None and len(current) == 1:
                    lines.append("    " * (ind + 1) + "pass")
                if mc:
                    vals = [self.tr.expr(v) for v in split_top(tokenize(mc.group(1)))]
                    cond = " or ".join(f"_c.eq({var}, {v})" for v in vals)
                    lines.append(f"{pad}{'if' if first else 'elif'} {cond}:")
                    rest = mc.group(2)
                else:
                    lines.append(f"{pad}else:" if not first else f"{pad}if True:")
                    rest = md.group(1)
                first = False
                current = [1]
                i += 1
                if rest.strip():
                    self.segs.insert(i, rest.strip())
                continue
            sub, i = self.statement(i, ind + 1)
            lines += sub
            if current is not None:
                current.append(1)
        if current is not None and len(current) == 1:
            lines.append("    " * (ind + 1) + "pass")
        return lines, i


def translate(source, name="script"):
    """Renvoie le code Python d'une fonction `run(_c)`."""
    b = Builder(segments(source))
    body, _ = b.block(0, 1, False)
    out = ["def run(_c):"]
    for d in b.defs:
        out += ["    " + line for line in d]
    out += body or ["    pass"]
    return "\n".join(out) + "\n"


def compile_script(source, name="script"):
    code = translate(source, name)
    ns = {"__builtins__": dict(SAFE_BUILTINS)}
    exec(compile(code, f"<natro:{name}>", "exec"), ns)  # noqa: S102 (code généré, accès limité)
    return ns["run"], code
