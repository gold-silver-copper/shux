# osc.awk: what a stretch of a pane's output says to the multiplexer. Prints a line each:
#   title TEXT        an OSC 0 or 2
#   notice AT TEXT    an OSC 9 (TEXT), or OSC 777;notify;TITLE;BODY (TITLE: BODY)
#   bell AT           a BEL that ends no OSC
#   keep N            the last N bytes are an OSC not ended yet: read them again with what follows
# AT is the byte where it is in `out`: -v base=N, where the stretch begins, plus its place in it.
# Portable awk (gawk, mawk, busybox), run with LC_ALL=C, fed the stretch on its standard input. It
# reads a line at a time (an OSC has no line end in it): a stretch made one string would cost mawk
# time in the square of its lines.
function osc(body, at,   k, v, p) {
  k = body; sub(/;.*/, "", k); v = substr(body, length(k) + 2)
  if (k == "0" || k == "2") print "title " v
  else if (k == "9") print "notice " at " " v
  else if (k == "777" && v ~ /^notify;/) { v = substr(v, 8); p = index(v, ";"); print "notice " at " " (p ? substr(v, 1, p - 1) ": " substr(v, p + 1) : v) }
}
# Each piece but a line's last ends at a BEL: an OSC opened in it and not ended by ESC \ is ended by
# that BEL; else the BEL is a bell. An OSC still open at the line's end is kept if the stretch ends there.
{
  m = split($0, part, "\007"); open = 0; here = base + at
  for (i = 1; i <= m; i++) {
    p = part[i]; open = 0
    while ((j = index(p, "\033]")) > 0) {
      rest = substr(p, j + 2); e = index(rest, "\033\\")
      if (e) { osc(substr(rest, 1, e - 1), here); p = substr(rest, e + 2); continue }
      open = 1; break
    }
    here += length(part[i]) + 1
    if (i < m) { if (open) osc(rest, here - 1); else print "bell " (here - 1) }
  }
  keep = open ? length(p) - j + 1 : 0
  at += length($0) + 1
}
END { if (keep) print "keep " keep }
