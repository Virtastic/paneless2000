"""What should our layer contain? Read from the build scripts themselves, so newly merged workstreams are
covered without touching the test: every `cp -a "$S/..." dest` in chroot-setup.sh is mapped back to the
project tree through the staging lines (`cp -a` / `rsync -a "$HERE/..." "$STAGE/..."`) in build.sh.
"""
import os, re, shlex


def _expand(tok, env):
    return re.sub(r"\$\{?(\w+)\}?", lambda m: env.get(m[1], m[0]), tok)


def _logical_lines(text):
    """Join continuation lines, drop here-documents and comments."""
    out, buf, heredoc = [], "", None
    for line in text.splitlines():
        if heredoc:
            if line.strip() == heredoc:
                heredoc = None
            continue
        m = re.search(r"<<-?\s*['\"]?(\w+)['\"]?", line)
        if m:
            heredoc = m[1]
            line = line[:m.start()]
        if line.rstrip().endswith("\\"):
            buf += line.rstrip()[:-1] + " "
            continue
        out.append(buf + line); buf = ""
    return out


def _commands(line):
    try:
        lex = shlex.shlex(line, posix=True, punctuation_chars=";&|(){}")
        lex.whitespace_split = True
        lex.commenters = "#"
        toks = list(lex)
    except ValueError:
        return
    cmd = []
    for t in toks:
        if t and set(t) <= set(";&|(){}"):
            if cmd:
                yield cmd
            cmd = []
        else:
            cmd.append(t)
    if cmd:
        yield cmd


def _copy_args(cmd):
    """(flags, sources, dest, excludes) of a cp/rsync command, or None."""
    if not cmd or cmd[0] not in ("cp", "rsync"):
        return None
    flags, args, exc, i = [], [], [], 1
    while i < len(cmd):
        a = cmd[i]
        if a.startswith("2>") or a.startswith(">"):
            break
        if a == "2" and i + 1 < len(cmd) and cmd[i + 1].startswith(">"):
            break
        if a == "--exclude":
            exc.append(cmd[i + 1]); i += 2; continue
        if a.startswith("--exclude="):
            exc.append(a.split("=", 1)[1])
        elif a.startswith("-"):
            flags.append(a)
        else:
            args.append(a)
        i += 1
    return (flags, args[:-1], args[-1], exc) if len(args) >= 2 else None


def stage_map(tree):
    """[(stage prefix, tree dir, excludes)] from build.sh, longest prefix first."""
    env = {"HERE": "@HERE", "STAGE": "@STAGE", "WORK": "@WORK"}
    out = []
    for line in _logical_lines(open(os.path.join(tree, "build.sh"), encoding="utf-8").read()):
        for cmd in _commands(line):
            c = _copy_args([_expand(t, env) for t in cmd])
            if not c or not c[2].startswith("@STAGE"):
                continue
            flags, srcs, dest, exc = c
            for s in srcs:
                if not s.startswith("@HERE"):
                    continue
                rel = s[len("@HERE"):].strip("/")
                d = dest[len("@STAGE"):].strip("/")
                # rsync "a/" "b/" copies contents; everything else copies the directory itself into an existing dest
                if not (s.endswith("/") or s.endswith("/.")):
                    base = os.path.basename(rel)
                    if dest.endswith("/") or d == "":
                        d = (d + "/" + base).strip("/")
                out.append((d, rel, exc))
    out.sort(key=lambda x: -len(x[0]))
    return out


def copies(tree):
    """Ordered [(tree path, contents_only, dest, no_clobber, excludes, line)] of everything chroot-setup.sh copies."""
    smap = stage_map(tree)
    env = {"S": "@S"}
    res, unmapped = [], []
    for line in _logical_lines(open(os.path.join(tree, "chroot-setup.sh"), encoding="utf-8").read()):
        for cmd in _commands(line):
            m = re.fullmatch(r"(\w+)=(.*)", cmd[0], re.S)
            if m and len(cmd) == 1:
                if m[1] != "S":                       # S= the stage directory itself
                    env[m[1]] = _expand(m[2], env)
                continue
            if cmd[0] == "tar" and "-C" in cmd:           # tar -C "$BR" --exclude=... -cf - . | tar -C / -xf -
                src = _expand(cmd[cmd.index("-C") + 1], env)
                if src.startswith("@S") and "-cf" in cmd:
                    exc = [c.split("=", 1)[1].lstrip("./") for c in cmd if c.startswith("--exclude=")]
                    c = (["-a"], [src + "/."], "/", [])
                    full_exc = exc
                else:
                    continue
            else:
                c = _copy_args([_expand(t, env) for t in cmd])
                full_exc = []
            if not c:
                continue
            flags, srcs, dest, _ = c
            if not dest.startswith("/"):
                continue
            for s in srcs:
                if not s.startswith("@S/"):
                    continue
                contents = s.endswith("/.")
                rel = s[3:].rstrip(".").strip("/") if contents else s[3:].strip("/")
                for st, td, exc in smap:
                    if rel == st or rel.startswith(st + "/"):
                        tp = (td + rel[len(st):]).strip("/")
                        res.append((tp, contents, dest, any("n" in f for f in flags if not f.startswith("--")),
                                    exc, full_exc))
                        break
                else:
                    unmapped.append(rel)
    return res, unmapped


def expected(tree):
    """path in image -> (tree file, workstream). Last writer wins; -n copies never overwrite."""
    out = {}
    res, unmapped = copies(tree)
    for tp, contents, dest, nocl, exc, full_exc in res:
        src = os.path.join(tree, tp)
        ws = tp.split("/")[0]
        if "*" in tp:
            import glob
            files = [(f, os.path.basename(f)) for f in glob.glob(src) if os.path.isfile(f)]
            base = dest.rstrip("/")
        elif os.path.isfile(src):
            files = [(src, os.path.basename(src))]
            base = dest.rstrip("/")
            if not dest.endswith("/") and "." in os.path.basename(dest):
                base, files = os.path.dirname(dest), [(src, os.path.basename(dest))]
        elif os.path.isdir(src):
            files = []
            for r, ds, fs in os.walk(src):
                for f in fs + [d for d in ds if os.path.islink(os.path.join(r, d))]:
                    p = os.path.join(r, f)
                    files.append((p, os.path.relpath(p, src)))
            base = dest.rstrip("/") if contents or not dest.endswith("/") else dest.rstrip("/") + "/" + os.path.basename(tp)
        else:
            out.setdefault("!missing-source", []).append(tp)
            continue
        for p, rel in files:
            if any(rel == x or rel.startswith(x + "/") for x in full_exc):
                continue
            ip = os.path.normpath(base + "/" + rel)
            if nocl and ip in out:
                continue
            out[ip] = (p, ws)
    return out, unmapped


def workstreams(tree):
    """CLAUDE.md table: folder -> status text."""
    st = {}
    if not os.path.exists(os.path.join(tree, "CLAUDE.md")):       # a clone of the repository: the table stays with the owner
        return st
    for line in open(os.path.join(tree, "CLAUDE.md"), encoding="utf-8"):
        m = re.match(r"^\|\s*(`[^|]+?)\s*\|(.*)\|\s*([^|]+?)\s*\|\s*$", line)
        if m:
            for f in re.findall(r"`([^`]+?)/?`", m[1]):
                st[f] = m[3]
    return st


def patch_state(tree, folder):
    """For each patch of a workstream: how many of its added lines are in the tree now?
    (reverse dry-runs break as soon as a later merge touches the context; added lines do not)."""
    pd = os.path.join(tree, folder, "patches")
    res = []
    if not os.path.isdir(pd):
        return res
    for pf in sorted(os.listdir(pd)):
        if not pf.endswith((".patch", ".diff")):
            continue
        cur, adds, texts = None, {}, {}
        for line in open(os.path.join(pd, pf), encoding="utf-8", errors="replace"):
            if line.startswith("+++ "):
                name = line[4:].split("\t")[0].strip().strip('"')
                cur = name.split("/", 1)[1] if re.match(r"^[ab]/|^[\w.+-]+/", name) and "/" in name else name
            elif line.startswith("+") and cur:
                s = line[1:].strip()
                if len(s) >= 12:
                    adds.setdefault(cur, []).append(s)
        n = hit = 0
        lost = []
        for f, ls in adds.items():
            cand = [os.path.join(tree, f), os.path.join(tree, folder, f)]
            p = next((c for c in cand if os.path.isfile(c)), None)
            have = {l.strip() for l in open(p, encoding="utf-8", errors="replace")} if p else set()
            h = sum(l in have for l in ls)
            n += len(ls); hit += h
            if h < len(ls):
                lost.append("%s (%d/%d)" % (f, h, len(ls)))
        res.append((pf, hit, n, lost))
    return res


if __name__ == "__main__":
    import sys
    t = sys.argv[1]
    exp, un = expected(t)
    print("missing sources:", exp.pop("!missing-source", []))
    print("not from the tree:", sorted(set(un)))
    from collections import Counter
    for k, v in Counter(w for _, w in exp.values()).most_common():
        print("%6d %s" % (v, k))
