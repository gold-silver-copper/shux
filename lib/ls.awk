# ls.awk: `shux ls`, from what lib/ls feeds it, a section at a time:
#   pane DIR STATE PID SIZE         a pane (STATE: runs, exited N, killed N, lost; - for none)
#   cwd PID DIR                     where a program is
# then `tail -c N` of each `out`, with GNU tail's `==> DIR/out <==` before each. It prints, a pane a
# line, tab-separated: DIR STATE NOTICE-AT NOTICE-WORDS TITLE CWD SIZE PID, where NOTICE-AT is the
# byte of the last notice (OSC 9, 777, a bell) in what was read (0: none), TITLE the last OSC 0 or 2,
# SIZE the size of `out`.
# Portable awk, run with LC_ALL=C, -v tailn=N.
function clean(s) { gsub(/[\001-\037\177]/, " ", s); return s }
function osc(body, at,   k, v, p) {
  k = body; sub(/;.*/, "", k); v = substr(body, length(k) + 2)
  if (k == "0" || k == "2") title[cur] = v
  else if (k == "9") { nat[cur] = at; nw[cur] = v }
  else if (k == "777" && v ~ /^notify;/) { v = substr(v, 8); p = index(v, ";"); nat[cur] = at; nw[cur] = p ? substr(v, 1, p - 1) ": " substr(v, p + 1) : v }
}
phase == 0 && $1 == "pane" { d = $2; order[++n] = d; st[d] = $3 " " ($3 == "exited" || $3 == "killed" ? $4 : ""); sub(/ $/, "", st[d]); i = $3 == "exited" || $3 == "killed" ? 5 : 4; pid[d] = $i; size[d] = $(i + 1); next }
phase == 0 && $1 == "cwd" { c = $0; sub(/^cwd [0-9]+ /, "", c); cwdof[$2] = c; next }
/^==> .*\/out <==$/ { phase = 1; cur = substr($0, 5, length($0) - 12); at = size[cur] > tailn ? size[cur] - tailn : 0; next }
phase == 1 && cur != "" {
  m = split($0, part, "\007"); here = at
  for (i = 1; i <= m; i++) {
    p = part[i]; open = 0
    while ((j = index(p, "\033]")) > 0) {
      rest = substr(p, j + 2); e = index(rest, "\033\\")
      if (e) { osc(substr(rest, 1, e - 1), here); p = substr(rest, e + 2); continue }
      open = 1; break
    }
    here += length(part[i]) + 1
    if (i < m) { if (open) osc(rest, here - 1); else { nat[cur] = here - 1; nw[cur] = "" } }
  }
  at += length($0) + 1
}
END {
  for (k = 1; k <= n; k++) {
    d = order[k]
    printf "%s\t%s\t%d\t%s\t%s\t%s\t%d\t%s\n", d, st[d], nat[d] + 0, clean(nw[d]), clean(title[d]), cwdof[pid[d]], size[d], pid[d]
  }
}
