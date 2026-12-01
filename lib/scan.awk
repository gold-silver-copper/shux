# scan.awk: where to replay a pane's `out` from, and what to set first. Its input is
#   grep -abo 'the sequences below' out
# (byte offset, a colon, the sequence), and -v w=OFFSET: the start of the shell window (the last
# 64 KiB, from a line's start). It prints `START ALT MODES`:
#   START  the byte to replay from: in the alternate screen, its last enter or clear there;
#          else the window, but never before the last clear of the main screen or alt exit;
#   ALT    1 if the program is in the alternate screen;
#   MODES  what sets again the modes set before START (for printf %b), or `-`.
# Run with LC_ALL=C.
{ off = $1; s = substr($0, length($1) + 2) }
s ~ /^\033\[\?/ {
  hl = substr(s, length(s)); split(substr(s, 4, length(s) - 4), m, ";")
  for (i in m) {
    k = m[i]
    if (k == 1049 || k == 1047 || k == 47) {
      if (hl == "h") { alt = 1; clr = off } else { alt = 0; altout = off + length(s) }
    } else mode[k] = hl
  }
  next
}
s == "\033[2J" || s == "\033c" { if (alt) clr = off; else mclr = off; next }
# xterm's modifyOtherKeys (CSI > 4 ; N m; no N: off).
s ~ /^\033\[>4/ { mok = substr(s, 5, length(s) - 5); sub(/^;/, "", mok); next }
s == "\033=" { mode["kp"] = "h"; next }
s == "\033>" { mode["kp"] = "l"; next }
# The kitty keyboard flags, a stack: CSI > n u pushes, CSI < n u pops n, CSI = n u sets the top.
s ~ /u$/ {
  c = substr(s, 3, 1); v = substr(s, 4, length(s) - 4); v = v == "" ? 1 : v + 0
  if (c == ">") ks[++kd] = v
  else if (c == "<") kd = kd > v ? kd - v : 0
  else ks[kd ? kd : (kd = 1)] = v
}
END {
  if (alt) st = clr
  else { st = w + 0; if (altout > st) st = altout; if (mclr != "" && mclr > st) st = mclr }
  out = ""
  for (k in mode) {
    if (k == "kp") out = out (mode[k] == "h" ? "\\033=" : "\\033>")
    else out = out "\\033[?" k mode[k]
  }
  for (i = 1; i <= kd; i++) out = out "\\033[>" ks[i] "u"
  if (mok != "" && mok != "0") out = out "\\033[>4;" mok "m"
  print st + 0, alt + 0, (out == "" ? "-" : out)
}
