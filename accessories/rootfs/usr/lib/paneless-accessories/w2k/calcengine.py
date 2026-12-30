"""Arithmetic engine replicating Windows 2000 calc.exe behaviour.

* 32 significant digits, Decimal arithmetic (exact like calc's ratpak, not float).
* Standard view: immediate execution (2+3*4 = 20).
* Scientific view: operator precedence and parentheses (2+3*4 = 14).
* Repeated '=' repeats the last operation; '%' = a*b/100.
* Hex/Oct/Bin with Qword/Dword/Word/Byte two's-complement word sizes.
"""
import math
from fractions import Fraction
from decimal import Decimal, Context, localcontext, InvalidOperation, DivisionByZero, Overflow

DIGITS = 32
CTX = Context(prec=48)
PI = Decimal("3.14159265358979323846264338327950288419716939937510582097494459")
ERR_DIV0 = "Cannot divide by zero."
ERR_INVALID = "Invalid input for function."
ERR_UNDEFINED = "Result of function is undefined."     # calc.exe strings 71-74
ERR_OVERFLOW = "Error: Positive Infinity."


class CalcError(Exception):
    pass


# ---------------------------------------------------------------- Decimal maths

def _eps():
    return Decimal(10) ** -(CTX.prec - 2)


def d_sin(x):
    with localcontext(CTX):
        x = x % (2 * PI)
        term = x
        s = x
        n = 1
        x2 = x * x
        while abs(term) > _eps():
            term = -term * x2 / ((2 * n) * (2 * n + 1))
            s += term
            n += 1
        return s


def d_cos(x):
    with localcontext(CTX):
        x = x % (2 * PI)
        term = Decimal(1)
        s = term
        n = 1
        x2 = x * x
        while abs(term) > _eps():
            term = -term * x2 / ((2 * n - 1) * (2 * n))
            s += term
            n += 1
        return s


def d_atan(x):
    with localcontext(CTX):
        if x == 0:
            return Decimal(0)
        if abs(x) > 1:
            r = PI / 2 - d_atan(1 / abs(x))
            return r if x > 0 else -r
        halvings = 0
        while abs(x) > Decimal("0.2"):
            x = x / (1 + (1 + x * x).sqrt())
            halvings += 1
        term = x
        s = x
        n = 1
        x2 = x * x
        while abs(term) > _eps():
            term = -term * x2
            s += term / (2 * n + 1)
            n += 1
        return s * (2 ** halvings)


def d_asin(x):
    with localcontext(CTX):
        if abs(x) > 1:
            raise CalcError(ERR_INVALID)
        if abs(x) == 1:
            return PI / 2 * x
        return d_atan(x / (1 - x * x).sqrt())


def d_acos(x):
    with localcontext(CTX):
        return PI / 2 - d_asin(x)


def d_pow(x, y):
    with localcontext(CTX):
        if y == y.to_integral_value() and abs(y) < 100000:
            if x == 0 and y < 0:
                raise CalcError(ERR_DIV0)
            return x ** int(y)
        if x < 0:
            # odd roots of negatives are allowed by calc: (-8)^(1/3) = -2
            inv = 1 / y
            if inv == inv.to_integral_value() and int(inv) % 2 == 1:
                return -((-x).ln() * y).exp()
            raise CalcError(ERR_INVALID)
        if x == 0:
            return Decimal(0)
        return (x.ln() * y).exp()


def d_root(x, y):
    with localcontext(CTX):
        if y == 0:
            raise CalcError(ERR_INVALID)
        if x < 0 and y == y.to_integral_value() and int(y) % 2 == 1:
            return -d_pow(-x, 1 / y)
        return d_pow(x, 1 / y)


def d_fact(x):
    if x < 0:
        raise CalcError(ERR_INVALID)
    if x == x.to_integral_value():
        n = int(x)
        if n > 3248:
            raise CalcError(ERR_OVERFLOW)
        with localcontext(CTX):
            return Decimal(math.factorial(n))
    if x > 3248:
        raise CalcError(ERR_OVERFLOW)
    return d_gamma(x + 1)


def d_gamma(x):
    """Gamma function to 32 digits: Stirling's series, after moving x up to where it converges fast enough."""
    with localcontext(Context(prec=60)):
        div = Decimal(1)
        while x < 60:
            div *= x
            x += 1
        n = 40                                   # Bernoulli numbers B2..B80
        a = [Fraction(0)] * (2 * n + 1)
        s = (x - Decimal("0.5")) * x.ln() - x + (2 * PI).ln() / 2
        for m in range(2 * n + 1):
            a[m] = Fraction(1, m + 1)
            for j in range(m, 0, -1):
                a[j - 1] = j * (a[j - 1] - a[j])
            if m >= 2 and m % 2 == 0:
                s += Decimal(a[0].numerator) / Decimal(a[0].denominator) / (m * (m - 1) * x ** (m - 1))
        return s.exp() / div


def clean(x):
    """Round to calc's internal precision; kill trig noise (sin(180)=0)."""
    with localcontext(CTX):
        x = +x
        if x != 0 and abs(x) < Decimal(10) ** -40:
            return Decimal(0)
        return x


# ---------------------------------------------------------------- engine

PREC = {"or": 1, "xor": 2, "and": 3, "lsh": 4, "rsh": 4, "+": 5, "-": 5,
        "*": 6, "/": 6, "mod": 6, "pow": 7, "root": 7}
WORD = {"qword": 64, "dword": 32, "word": 16, "byte": 8}


class Engine:
    def __init__(self):
        self.scientific = False
        self.base = 10
        self.angle = "deg"
        self.word = "qword"
        self.grouping = False
        self.fe = False
        self.memory = Decimal(0)
        self.stats = []
        self.reset()

    # ---- state
    def reset(self):
        self.value = Decimal(0)
        self.entry = None          # mantissa string being typed
        self.exp_entry = None      # exponent string being typed (after Exp)
        self.stack = []            # [(value, op)] precedence stack
        self.parens = []           # saved stacks for '('
        self.pending = None        # standard view: (acc, op)
        self.last = None           # (op, operand) for repeated '='
        self.error = None
        self.just_evaluated = False

    def clear_entry(self):
        if self.error:
            self.reset()
            return
        self.value = Decimal(0)
        self.entry = None
        self.exp_entry = None

    # ---- helpers
    @property
    def bits(self):
        return WORD[self.word]

    def to_int(self, v):
        n = int(v)  # truncates toward zero, like calc
        m = 1 << self.bits
        n &= m - 1
        if n >= m >> 1:
            n -= m
        return n

    def norm(self, v):
        if self.base != 10:
            return Decimal(self.to_int(v))
        v = clean(v)
        if abs(v) >= Decimal(10) ** 10000:
            raise CalcError(ERR_OVERFLOW)
        return v

    def current(self):
        """Value of the display (commits typing)."""
        if self.entry is not None:
            self.value = self.parse_entry()
        return self.value

    def parse_entry(self):
        s = self.entry or "0"
        if self.base != 10:
            n = int(s, self.base)
            m = 1 << self.bits
            if n >= m >> 1:
                n -= m
            return Decimal(n)
        neg = s.startswith("-")
        body = s.lstrip("-")
        if body.endswith("."):
            body = body[:-1]
        v = Decimal(body or "0")
        if self.exp_entry is not None:
            e = self.exp_entry
            v = v.scaleb(int(e) if e not in ("", "-", "+") else 0, CTX)
        return -v if neg else v

    def max_digits(self):
        if self.base == 10:
            return DIGITS
        return {16: self.bits // 4, 8: (self.bits + 2) // 3, 2: self.bits}[self.base]

    # ---- input
    def digit(self, ch):
        if self.error:
            return
        ch = ch.upper()
        if int(ch, 16) >= self.base:
            return
        if self.just_evaluated or self.entry is None:
            self.entry = ""
            self.exp_entry = None
            self.just_evaluated = False
        if self.exp_entry is not None:
            e = self.exp_entry
            if len(e.lstrip("+-")) < 4:
                self.exp_entry = (e if e not in ("0", "+0") else e[:-1]) + ch
            return
        body = self.entry.lstrip("-")
        ndig = len(body.replace(".", "").lstrip("0")) if "." not in body else len(body.replace(".", ""))
        if ndig >= self.max_digits():
            return
        if body == "0":
            self.entry = self.entry[:-1] + ch
        else:
            self.entry += ch
        if self.base != 10:
            self.value = self.parse_entry()
            # wrap like calc: typing past the word size is refused above

    def point(self):
        if self.error or self.base != 10 or self.exp_entry is not None:
            return
        if self.just_evaluated or self.entry is None:
            self.entry = "0"
            self.just_evaluated = False
        if "." not in self.entry:
            if self.entry in ("", "-"):
                self.entry += "0"
            self.entry += "."

    def backspace(self):
        if self.error:
            return
        if self.exp_entry is not None:
            if self.exp_entry:
                self.exp_entry = self.exp_entry[:-1]
            else:
                self.exp_entry = None
            return
        if self.entry is None:
            return  # calc ignores Backspace on a result
        self.entry = self.entry[:-1]
        if self.entry in ("", "-"):
            self.entry = "0"

    def negate(self):
        if self.error:
            return
        if self.exp_entry is not None:
            e = self.exp_entry
            self.exp_entry = e[1:] if e.startswith("-") else "-" + e.lstrip("+")
            return
        if self.entry is not None and not self.just_evaluated:
            if self.base != 10:
                self.value = self.norm(-self.parse_entry())
                self.entry = None
                return
            self.entry = self.entry[1:] if self.entry.startswith("-") else "-" + self.entry
            if self.entry in ("-0",):
                self.entry = "0"
            return
        self.value = self.norm(-self.current())

    def exp(self):
        if self.error or self.base != 10:
            return
        if self.entry is None or self.just_evaluated:
            v = self.current()
            self.entry = self.fmt_plain(v)
            self.just_evaluated = False
        if self.exp_entry is None:
            self.exp_entry = "+0"

    # ---- binary operators
    def apply(self, a, op, b):
        with localcontext(CTX) as c:
            c.traps[DivisionByZero] = True
            c.traps[InvalidOperation] = True
            try:
                if self.base != 10:
                    x, y = self.to_int(a), self.to_int(b)
                    if op == "+": r = x + y
                    elif op == "-": r = x - y
                    elif op == "*": r = x * y
                    elif op == "/":
                        if y == 0: raise CalcError(ERR_DIV0)
                        r = abs(x) // abs(y) * (1 if (x < 0) == (y < 0) else -1)
                    elif op == "mod":
                        if y == 0: raise CalcError(ERR_DIV0)
                        r = abs(x) % abs(y) * (1 if x >= 0 else -1)
                    elif op == "and": r = x & y
                    elif op == "or": r = x | y
                    elif op == "xor": r = x ^ y
                    elif op == "lsh": r = x << (y & 63)
                    elif op == "rsh": r = x >> (y & 63)
                    elif op == "pow":
                        if y < 0: r = 0
                        else: r = pow(x, y, 1 << self.bits)
                    elif op == "root":
                        r = int(d_root(Decimal(x), Decimal(y)))
                    else: r = y
                    return self.norm(Decimal(r))
                if op == "+": r = a + b
                elif op == "-": r = a - b
                elif op == "*": r = a * b
                elif op == "/":
                    if b == 0: raise CalcError(ERR_DIV0 if a else ERR_UNDEFINED)
                    r = a / b
                elif op == "mod":
                    if b == 0: raise CalcError(ERR_DIV0)
                    r = a % b  # Decimal % keeps the dividend's sign, like calc
                elif op == "pow": r = d_pow(a, b)
                elif op == "root": r = d_root(a, b)
                elif op in ("and", "or", "xor", "lsh", "rsh"):
                    x, y = int(a), int(b)
                    r = Decimal({"and": x & y, "or": x | y, "xor": x ^ y,
                                 "lsh": x << (y & 63), "rsh": x >> (y & 63)}[op])
                else: r = b
                return self.norm(r)
            except DivisionByZero:
                raise CalcError(ERR_DIV0)
            except (InvalidOperation, ValueError):
                raise CalcError(ERR_INVALID)
            except Overflow:
                raise CalcError(ERR_OVERFLOW)

    def _guard(self, fn, *a):
        if self.error:
            return
        try:
            fn(*a)
        except CalcError as e:
            self.error = str(e)
            self.entry = None
            self.stack = []
            self.parens = []
            self.pending = None

    def operator(self, op):
        self._guard(self._operator, op)

    def _operator(self, op):
        typed = self.entry is not None and not self.just_evaluated
        v = self.current()
        self.entry = None
        self.exp_entry = None
        self.just_evaluated = False
        if not self.scientific:
            if self.pending and typed:
                acc, pop = self.pending
                v = self.apply(acc, pop, v)
                self.value = v
            self.pending = (v, op)
            self.last = None
            return
        # scientific: precedence
        if self.stack and not typed and self._last_was_op:
            # operator replaces the previous operator (calc behaviour)
            self.stack[-1] = (self.stack[-1][0], op)
            return
        p = PREC[op]
        while self.stack and PREC[self.stack[-1][1]] >= p:
            a, o = self.stack.pop()
            v = self.apply(a, o, v)
        self.value = v
        self.stack.append((v, op))
        self._last_was_op = True

    _last_was_op = False

    def equals(self):
        self._guard(self._equals)

    def _equals(self):
        typed = self.entry is not None and not self.just_evaluated
        v = self.current()
        self.entry = None
        self.exp_entry = None
        if not self.scientific:
            if self.pending:
                acc, op = self.pending
                r = self.apply(acc, op, v)
                self.last = (op, v)
                self.pending = None
                self.value = r
            elif self.last:
                op, b = self.last
                self.value = self.apply(v, op, b)
            self.just_evaluated = True
            return
        # close every open parenthesis
        while self.parens:
            v = self._collapse(v)
            self.stack = self.parens.pop()
        if self.stack:
            last_op = self.stack[-1][1]
            v0 = v
            v = self._collapse(v)
            self.last = (last_op, v0)
        elif self.last and not typed:
            op, b = self.last
            v = self.apply(v, op, b)
        self.stack = []
        self.value = v
        self.just_evaluated = True
        self._last_was_op = False

    def _collapse(self, v):
        while self.stack:
            a, o = self.stack.pop()
            v = self.apply(a, o, v)
        return v

    def paren_open(self):
        if self.error or not self.scientific:
            return
        if len(self.parens) >= 25:
            return
        self.parens.append(self.stack)
        self.stack = []
        self.entry = None
        self.value = Decimal(0)
        self._last_was_op = False

    def paren_close(self):
        self._guard(self._paren_close)

    def _paren_close(self):
        if not self.parens:
            return
        v = self.current()
        self.entry = None
        v = self._collapse(v)
        self.stack = self.parens.pop()
        self.value = v
        self.just_evaluated = True
        self._last_was_op = False

    # ---- unary functions
    def unary(self, name, inv=False, hyp=False):
        self._guard(self._unary, name, inv, hyp)

    def _to_rad(self, x):
        if self.angle == "deg":
            return x * PI / 180
        if self.angle == "grad":
            return x * PI / 200
        return x

    def _from_rad(self, x):
        if self.angle == "deg":
            return x * 180 / PI
        if self.angle == "grad":
            return x * 200 / PI
        return x

    def _unary(self, name, inv, hyp):
        x = self.current()
        with localcontext(CTX) as c:
            c.traps[InvalidOperation] = True
            c.traps[DivisionByZero] = True
            try:
                r = self._fn(name, x, inv, hyp)
            except DivisionByZero:
                raise CalcError(ERR_DIV0)
            except (InvalidOperation, ValueError, OverflowError):
                raise CalcError(ERR_INVALID)
        self.value = self.norm(r)
        self.entry = None
        self.exp_entry = None
        self.just_evaluated = True
        self._last_was_op = False

    def _fn(self, name, x, inv, hyp):
        if name == "sqrt":
            if x < 0:
                raise CalcError(ERR_INVALID)
            return x.sqrt()
        if name == "recip":
            if x == 0:
                raise CalcError(ERR_DIV0)
            return 1 / x
        if name == "percent":
            if self.scientific:
                return x
            if self.pending:
                return self.pending[0] * x / 100
            return Decimal(0)
        if name == "sq":
            return x.sqrt() if inv and x >= 0 else (x * x if not inv else self._bad())
        if name == "cube":
            return d_root(x, Decimal(3)) if inv else x * x * x
        if name == "ln":
            if inv:
                return x.exp()
            if x <= 0:
                raise CalcError(ERR_INVALID)
            return x.ln()
        if name == "log":
            if inv:
                return Decimal(10) ** x
            if x <= 0:
                raise CalcError(ERR_INVALID)
            return x.log10()
        if name == "fact":
            return d_fact(x)
        if name == "pi":
            return PI * 2 if inv else +PI
        if name == "int":
            ip = x.to_integral_value(rounding="ROUND_DOWN")
            return x - ip if inv else ip
        if name == "not":
            return Decimal(~self.to_int(x)) if self.base != 10 else Decimal(~int(x))
        if name == "dms":
            if inv:  # dms -> degrees
                sign = -1 if x < 0 else 1
                x = abs(x)
                d = x.to_integral_value(rounding="ROUND_DOWN")
                rest = (x - d) * 100
                m = rest.to_integral_value(rounding="ROUND_DOWN")
                s = (rest - m) * 100
                return sign * (d + m / 60 + s / 3600)
            sign = -1 if x < 0 else 1
            x = abs(x)
            d = x.to_integral_value(rounding="ROUND_DOWN")
            mf = (x - d) * 60
            m = mf.to_integral_value(rounding="ROUND_DOWN")
            s = (mf - m) * 60
            return sign * (d + m / 100 + s / 10000)
        if name in ("sin", "cos", "tan"):
            if hyp:
                if inv:
                    if name == "sin":
                        return (x + (x * x + 1).sqrt()).ln()
                    if name == "cos":
                        if x < 1:
                            raise CalcError(ERR_INVALID)
                        return (x + (x * x - 1).sqrt()).ln()
                    if abs(x) >= 1:
                        raise CalcError(ERR_INVALID)
                    return ((1 + x) / (1 - x)).ln() / 2
                ex, emx = x.exp(), (-x).exp()
                if name == "sin":
                    return (ex - emx) / 2
                if name == "cos":
                    return (ex + emx) / 2
                return (ex - emx) / (ex + emx)
            if inv:
                if name == "sin":
                    return self._from_rad(d_asin(x))
                if name == "cos":
                    return self._from_rad(d_acos(x))
                return self._from_rad(d_atan(x))
            r = self._to_rad(x)
            if name == "sin":
                return clean(d_sin(r))
            if name == "cos":
                return clean(d_cos(r))
            c = clean(d_cos(r))
            if c == 0:
                raise CalcError(ERR_INVALID)
            return clean(d_sin(r)) / c
        raise CalcError(ERR_INVALID)

    def _bad(self):
        raise CalcError(ERR_INVALID)

    # ---- memory
    def mem(self, what):
        if self.error:
            return
        if what == "MC":
            self.memory = Decimal(0)
        elif what == "MR":
            self.value = self.norm(self.memory)
            self.entry = None
            self.just_evaluated = True
        elif what == "MS":
            self.memory = self.current()
            self.just_evaluated = True
            self.entry = None
        elif what == "M+":
            try:
                self.memory = self.norm(self.memory + self.current())
            except CalcError as e:
                self.error = str(e)
            self.just_evaluated = True
            self.entry = None

    # ---- statistics
    def stat(self, what, inv=False):
        if self.error:
            return
        d = self.stats
        n = len(d)
        with localcontext(CTX):
            if what == "Dat":
                d.append(self.current())
                self.entry = None
                self.just_evaluated = True
                return
            if what == "Sum":
                r = sum((x * x for x in d), Decimal(0)) if inv else sum(d, Decimal(0))
            elif what == "Ave":
                if n == 0:
                    self.error = ERR_DIV0
                    return
                r = (sum((x * x for x in d), Decimal(0)) if inv else sum(d, Decimal(0))) / n
            elif what == "s":
                k = n if inv else n - 1
                if k <= 0:
                    self.error = ERR_DIV0
                    return
                m = sum(d, Decimal(0)) / n
                r = (sum(((x - m) ** 2 for x in d), Decimal(0)) / k).sqrt()
            else:
                return
        self.value = self.norm(r)
        self.entry = None
        self.just_evaluated = True

    # ---- radix
    def set_base(self, b):
        v = self.current()
        self.entry = None
        self.exp_entry = None
        self.base = b
        self.value = self.norm(v) if b != 10 else Decimal(self.to_int(v)) if v != v.to_integral_value() else v
        if b != 10:
            self.stack = [(self.norm(a), o) for a, o in self.stack]

    def set_word(self, w):
        self.word = w
        self.value = self.norm(self.current())
        self.entry = None

    # ---- formatting
    def fmt_plain(self, v):
        """Decimal -> calc display string for base 10 (without grouping)."""
        if v == 0:
            return "0."
        with localcontext(Context(prec=DIGITS)):
            r = (+v).normalize()
        sign, digs, exp = r.as_tuple()
        adj = r.adjusted()
        nd = len(digs)
        sci = self.fe or adj >= DIGITS or (adj < 0 and (-adj - 1 + nd) > DIGITS)
        s = "-" if sign else ""
        if sci:
            m = "".join(map(str, digs))
            mant = m[0] + "." + m[1:]
            return "%s%se%s%d" % (s, mant, "+" if adj >= 0 else "-", abs(adj))
        txt = "{:f}".format(r.copy_abs())
        if "." not in txt:
            txt += "."
        return s + txt

    def group(self, txt):
        if not self.grouping:
            return txt
        if self.base == 10:
            neg = txt.startswith("-")
            t = txt.lstrip("-")
            if "e" in t:
                return txt
            ip, _, fp = t.partition(".")
            ip = "{:,}".format(int(ip)) if ip else ip
            return ("-" if neg else "") + ip + "." + fp
        # hex/bin group by 4, octal by 3 (calc uses spaces)
        n = 3 if self.base == 8 else 4
        out = []
        while txt:
            out.insert(0, txt[-n:])
            txt = txt[:-n]
        return " ".join(out)

    def display(self):
        if self.error:
            return self.error
        if self.base != 10:
            if self.entry is not None and not self.just_evaluated:
                n = int(self.parse_entry())
            else:
                n = self.to_int(self.value)
            n &= (1 << self.bits) - 1
            txt = {16: "%X", 8: "%o", 2: None}[self.base]
            s = format(n, "b") if txt is None else txt % n
            return self.group(s)
        if self.entry is not None and not self.just_evaluated:
            e = self.entry
            if "." not in e:
                e += "."
            if self.exp_entry is not None:
                ee = self.exp_entry
                sign = "-" if ee.startswith("-") else "+"
                num = ee.lstrip("+-") or "0"
                if num != "0":
                    num = num.lstrip("0") or "0"
                return self.group(e) + "e" + sign + num
            return self.group(e)
        return self.group(self.fmt_plain(self.value))

    def copy_text(self):
        t = self.display()
        if self.error:
            return t
        t = t.replace(",", "").replace(" ", "")
        if t.endswith("."):
            t = t[:-1]
        return t
