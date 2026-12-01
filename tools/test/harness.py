#!/usr/bin/env python3
"""shux's test bench: run by `run` in a container. Panes of shux, a shux viewer in a fux pane (fux's
emulator plays the user's terminal: its `shown/screen` is what a person sees), and ground truth in
other fux panes running the same programs directly. Each check prints `ok` or `FAIL`; it exits 1 if
any failed. Screens are compared with ground truth where the screen is the property; nothing is
compared with a stored screen."""
import glob, os, re, statistics, subprocess, sys, time

R = os.environ["XDG_RUNTIME_DIR"]
SHUX = f"{R}/shux"
failures = []


def check(ok, what, detail=""):
    print(("ok   " if ok else "FAIL ") + what + (f": {detail}" if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(what)
    return ok


def sh(cmd, **kw):
    return subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, **kw).stdout.strip()


def until(cond, timeout=5.0, step=0.02):
    end = time.time() + timeout
    while time.time() < end:
        v = cond()
        if v:
            return v
        time.sleep(step)
    return cond()


def lines(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return [l.rstrip("\n").rstrip() for l in f]
    except OSError:
        return []


def start(pane, *argv, env=None):
    e = dict(os.environ, COLUMNS="100", LINES="30", **(env or {}))
    return subprocess.run(["shux", "start", pane, "--", *argv], capture_output=True, text=True, env=e, cwd="/root").stdout.strip()


def fux_start(pane, *argv, cols=100, rows=30):
    e = dict(os.environ, COLUMNS=str(cols), LINES=str(rows))
    return subprocess.run(["fux", "start", pane, "--", *argv], capture_output=True, text=True, env=e, cwd="/root").stdout.strip()


def write(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_NONBLOCK)
    try:
        os.write(fd, data.encode() if isinstance(data, str) else data)
    finally:
        os.close(fd)


class Term:
    """A fux pane: the terminal a person looks at (a shux viewer in it), or ground truth."""
    def __init__(self, d):
        self.d = d

    def screen(self):
        return lines(f"{self.d}/shown/screen")

    def text(self):
        return "\n".join(self.screen())

    def keys(self, s, gap=0.0):
        for c in ([s] if not gap else list(s)):
            write(f"{self.d}/in", c)
            if gap:
                time.sleep(gap)

    def seen(self, pat, timeout=5):
        return until(lambda: re.search(pat, self.text(), re.M), timeout)

    def modes(self):
        return open(f"{self.d}/modes").read().split() if os.path.exists(f"{self.d}/modes") else []


def viewer(ws="main", cols=100, rows=30):
    return Term(fux_start(f"t/v{time.time_ns()}", "shux", "view", ws, cols=cols, rows=rows))


def differ(a, b, rows=30):
    a, b = (a + [""] * rows)[:rows], (b + [""] * rows)[:rows]
    # (The viewer's word in the corner, such as `.go`'s `2/3 vi`, is its own, not the pane's.)
    a[-1] = re.sub(r"\s+\d+/\d+ \S.*$", "", a[-1]).rstrip()
    return [i for i in range(rows) if a[i] != b[i]]


def clean():
    for d in glob.glob(f"{SHUX}/*/") + glob.glob(f"{R}/fux/t/"):
        sh(f'for p in "{d}"*/; do [ -p "$p/ctl" ] && echo kill > "$p/ctl"; done; sleep 0.3; rm -rf "{d}"')
    sh(f'rm -rf {SHUX}/.view.* /root/.cache/shux-keys')


# ---- the contracts

def outtext(p):
    try:
        return open(f"{p}/out", "rb").read().decode("utf-8", "replace")
    except OSError:
        return ""


def tty_size(p):
    pid = open(f"{p}/pid").read().strip()
    return sh(f"stty -F $(readlink /proc/{pid}/fd/0) size")


def t_holder():
    clean()
    p = start("main/a", "bash", "--norc")
    check(sorted(os.listdir(p)) == ["in", "out", "pid"], "a pane is `in`, `out` and `pid`", str(sorted(os.listdir(p))))
    write(f"{p}/in", "sleep 30\n"); time.sleep(0.3); write(f"{p}/in", "\x03"); time.sleep(0.3); write(f"{p}/in", "echo rc=$?\n")
    check(until(lambda: "rc=130" in outtext(p), 3), "Ctrl-C reaches the program (rc=130)")
    q = start("main/q", "sh", "-c", "exit 3")
    check(until(lambda: lines(f"{q}/state") == ["exited 3"], 3), "a program's exit code is in `state`", str(lines(f"{q}/state")))
    write(f"{p}/in", "printf '\\033]0;my title\\007'; cd /usr\n"); time.sleep(0.4)
    sh(f"shux notify {p} build done")
    ls = {l.split("\t")[0]: l.split("\t") for l in sh("shux ls").splitlines()}
    a = ls.get(p, [])
    check(len(a) >= 6 and a[1] == "runs" and a[3] == "build done" and a[4] == "my title" and a[5] == "/usr"
          and ls.get(q, ["", ""])[1] == "exited 3", "`shux ls` says state, notice, title, directory", str(a))
    os.rename(p, f"{SHUX}/main/renamed"); time.sleep(0.3); p = f"{SHUX}/main/renamed"
    write(f"{p}/in", "echo after-rename\n")
    check(until(lambda: "after-rename\r\n" in outtext(p), 3), "a renamed pane keeps working")
    pid = open(f"{p}/pid").read().strip()
    sh(f"shux close {p}")
    check(until(lambda: not os.path.exists(f"/proc/{pid}"), 3), "`shux close` hangs the program up")
    r = start("main/r", "bash", "--norc"); pid = open(f"{r}/pid").read().strip()
    sh(f"rm -r {r}")
    check(until(lambda: not os.path.exists(f"/proc/{pid}"), 5), "`rm -r` of a pane hangs its program up")


def t_view():
    clean()
    for n in ["one", "two", "3"]:
        start(f"main/{n}", "bash", "--norc"); time.sleep(0.05)
    for n in ["one", "two", "3"]:
        write(f"{SHUX}/main/{n}/in", f"echo i-am-{n}\n")
    v = viewer()
    check(v.seen("^i-am-one"), "the viewer shows the first tab")
    # Typing latency: a key into the viewer, its echo on the terminal.
    lat = []
    for i in range(60):
        c = "abcdefghijklmnopqrstuvwxyz"[i % 26]
        before = v.text().count(c)
        t0 = time.time(); v.keys(c)
        if until(lambda: v.text().count(c) > before, 2, 0.001):
            lat.append(time.time() - t0)
    v.keys("\x15")
    # Ctrl-C, Ctrl-Z and Ctrl-\ typed in the terminal go to the program, not to the viewer (whose
    # terminal must make no signal of them).
    v.keys("sleep 30\r"); time.sleep(0.4); v.keys("\x03"); time.sleep(0.4); v.keys("echo rc=$?\r")
    check(v.seen("^rc=130") and not os.path.exists(f"{v.d}/state"), "Ctrl-C typed in the viewer reaches the program, and the viewer lives",
          lines(f"{v.d}/state") or v.text()[-300:])
    v.keys("\x1a\x1c"); time.sleep(0.5)
    check(not os.path.exists(f"{v.d}/state"), "so do Ctrl-Z and Ctrl-\\", str(lines(f"{v.d}/state")))
    v.keys("\x15")
    # The terminal resized: the shown pane follows.
    write(f"{v.d}/ctl", "resize 90 25\n")
    check(until(lambda: tty_size(f"{SHUX}/main/one") == "25 90", 3), "the terminal resized: the shown pane follows",
          tty_size(f"{SHUX}/main/one"))
    write(f"{v.d}/ctl", "resize 100 30\n"); time.sleep(0.5)
    if lat:
        check(statistics.median(lat) < 0.05, f"typing: median {statistics.median(lat)*1000:.1f} ms, p95 {sorted(lat)[int(len(lat)*.95)-1]*1000:.1f} ms")
    # The picker: Enter on the tab named 3 (a number that is not its place), C-b n, C-b 1.
    v.keys("\x02"); check(v.seen("w tabs 3"), "C-b shows the picker")
    check(v.seen(r"│.*i-am-one"), "with the chosen tab's last lines beside the list", v.text()[-600:])
    v.keys("s"); check(v.seen(r"│.*one .*two") or v.seen(r"main · "), "s shows the workspaces, with their tabs", v.text()[-600:])
    v.keys("w"); v.seen("w tabs 3")
    v.keys("/3\r"); check(v.seen("^i-am-3"), "/3 enter goes to the tab named 3")
    v.keys("\x02"); v.seen("w tabs"); v.keys("1"); check(v.seen("^i-am-one") and not v.seen("w tabs", 0.3), "C-b 1 goes to the first tab")
    v.keys("\x02"); v.seen("w tabs"); v.keys("n"); check(v.seen("^i-am-two"), "C-b n goes to the next")
    # x y on the row chosen; c a new tab.
    v.keys("\x02"); v.seen("w tabs"); v.keys("\x1b[B"); time.sleep(0.3); v.keys("xy")
    check(until(lambda: not os.path.exists(f"{SHUX}/main/3"), 3), "↓ x y closes the row chosen")
    v.keys("\x02"); v.seen("w tabs"); v.keys("c")
    check(until(lambda: len(glob.glob(f"{SHUX}/main/*/pid")) == 3, 3), "C-b c starts a tab")
    v.keys("echo in-new-tab\r"); check(v.seen("in-new-tab"), "what is typed after C-b c goes to the new tab")
    # A notice of another tab, and space to it.
    sh(f"shux notify {SHUX}/main/one done"); time.sleep(0.8)
    v.keys("\x02"); v.seen("w tabs"); v.keys(" "); check(v.seen("^i-am-one"), "space goes to the tab with a notice")
    # Detach and attach again.
    v.keys("\x02"); v.seen("w tabs"); v.keys("d")
    check(until(lambda: os.path.exists(f"{v.d}/state"), 3), "C-b d detaches")
    w = viewer(); check(w.seen("^i-am-one"), "a new viewer shows the tabs again")
    left = glob.glob(f"{SHUX}/.ui.*") + glob.glob(f"{SHUX}/.pick.*")
    check(until(lambda: not (glob.glob(f"{SHUX}/.ui.*") + glob.glob(f"{SHUX}/.pick.*")), 3), "the picker leaves nothing", str(left))
    log = "/root/.cache/shux-keys/picker.log"
    check(not os.path.exists(log) or not open(log).read().strip(), "no error in picker.log", open(log).read()[:300] if os.path.exists(log) else "")


PROGRAMS = {
    "shell": (["bash", "--norc"], ["for i in $(seq 1 60); do echo line $i; done\r", "printf '\\033[1mbold\\033[m done\\n'\r"]),
    "vi": (["vi", "-u", "NONE", "/root/f.txt"], ["Gonew line here\x1b", ":set nu\r"]),
    "less": (["less", "/root/long.txt"], ["35g"]),
}


def t_replay():
    """After switching away and back, and after detach and attach, a pane looks as the same program
    run directly in a fux pane does."""
    clean()
    sh("seq 1 40 | sed 's/^/text /' > /root/f.txt; seq 1 500 | sed 's/^/long line /' > /root/long.txt")
    for name, (argv, keys) in PROGRAMS.items():
        clean()
        p = start(f"main/{name}", *argv)
        start("main/other", "bash", "--norc")
        truth = Term(fux_start(f"t/truth{name}", *argv))
        time.sleep(1)
        for k in keys:
            write(f"{p}/in", k); truth.keys(k); time.sleep(0.5)
        time.sleep(0.8)
        v = viewer(); time.sleep(1.2)
        d0 = differ(v.screen(), truth.screen())
        v.keys("\x02"); v.seen("w tabs"); v.keys("n"); time.sleep(0.8)
        v.keys("\x02"); v.seen("w tabs"); v.keys("p"); time.sleep(1.2)
        d1 = differ(v.screen(), truth.screen())
        check(not d0 and not d1, f"{name}: as ground truth when first shown, and after a switch", f"rows differing {d0} then {d1}")


def t_modes_and_queries():
    clean()
    # A pane that sets modes, and asks the terminal where its cursor is, noting what it reads.
    a = start("main/a", "bash", "-c", "printf '\\033[?1000h\\033[?1006h\\033[?2004h\\033[?1h'; stty raw -echo; "
              "printf '\\033[6n\\033P$qm\\033\\\\'; echo MARK-a; exec cat > /root/a.in")
    # (Not a shell: bash sets bracketed paste itself.)
    start("main/b", "sh", "-c", "echo MARK-b; exec cat")
    v = viewer(); v.seen("MARK-a")
    time.sleep(0.5)
    got = sorted(v.modes())
    check(any("mouse" in m for m in got) and "paste" in got, "the shown pane's modes are the terminal's", str(got))
    v.keys("\x02"); v.seen("w tabs"); v.keys("n"); time.sleep(0.8)
    check(not any("mouse" in m or m == "paste" for m in v.modes()), "they do not leak into the next tab", str(v.modes()))
    v.keys("\x02"); v.seen("w tabs"); v.keys("p"); time.sleep(0.8)
    check(any("mouse" in m for m in v.modes()) and "paste" in v.modes(), "and are set again when it is back", str(v.modes()))
    n = len(open("/root/a.in", "rb").read())
    check(n == 0, "a replayed query is not answered into the program again", f"it read {n} bytes")


def t_flood():
    clean()
    p = start("main/f", "bash", "--norc"); v = viewer(); v.seen(r"\$|#")
    t0 = time.time(); v.keys("seq 1 2000000\r")
    v.seen("^2000000$", 30); shux_s = time.time() - t0
    d = Term(fux_start("t/direct", "bash", "--norc")); time.sleep(0.5)
    t0 = time.time(); d.keys("seq 1 2000000\r"); d.seen("^2000000$", 30); fux_s = time.time() - t0
    check(shux_s < fux_s * 2 + 0.5, f"seq 1 2000000: shux {shux_s:.2f} s, fux {fux_s:.2f} s")


def t_rotate():
    clean()
    p = start("main/big", "bash", "--norc", env={"SHUX_MAX_OUT": str(4 << 20), "SHUX_KEEP_OUT": str(1 << 20)})
    write(f"{p}/in", "seq 1 1500000; echo END-MARK\n")
    used = lambda: int(sh(f"du -k {p}/out | cut -f1") or 0)
    until(lambda: "END-MARK\r\n" in outtext(p)[-200:], 20)
    ok = until(lambda: used() < 3000, 6)
    check(ok, f"out past SHUX_MAX_OUT is punched to its last part ({used()} KiB kept, of {os.path.getsize(f'{p}/out') >> 10})")
    v = viewer(); check(v.seen("END-MARK"), "and a viewer shows it after that")


def main():
    only = sys.argv[1:] or ["holder", "view", "replay", "modes", "flood", "rotate"]
    tests = dict(holder=t_holder, view=t_view, replay=t_replay, modes=t_modes_and_queries, flood=t_flood, rotate=t_rotate)
    for name in only:
        print(f"## {name}", flush=True)
        try:
            tests[name]()
        except Exception as e:
            check(False, f"{name} ran", repr(e))
    clean()
    print(f"# {len(failures)} failed" + (": " + "; ".join(failures) if failures else ""), flush=True)
    sys.exit(1 if failures else 0)


main()
