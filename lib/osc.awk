# osc.awk: what a chunk of a pane's output says to the multiplexer. Prints a line each:
#   title TEXT    an OSC 0 or 2
#   notice TEXT   an OSC 9 (TEXT), or OSC 777;notify;TITLE;BODY (TITLE: BODY)
#   bell          a BEL that ends no OSC
#   keep N        the last N bytes are an OSC not ended yet: read them again with what follows
# Portable awk (gawk, mawk, busybox), run with LC_ALL=C, fed the chunk on its standard input. It
# reads a line at a time (an OSC has no line end in it): a chunk made one string would cost mawk
# time in the square of its lines.
function osc(body,   k, v, p) {
  k = body; sub(/;.*/, "", k); v = substr(body, length(k) + 2)
  if (k == "0" || k == "2") print "title " v
  else if (k == "9") print "notice " v
  else if (k == "777" && v ~ /^notify;/) { v = substr(v, 8); p = index(v, ";"); print "notice " (p ? substr(v, 1, p - 1) ": " substr(v, p + 1) : v) }
}
# Each piece but a line's last ends at a BEL: an OSC opened in it and not ended by ESC \ is ended by
# that BEL; else the BEL is a bell. An OSC still open at the line's end is kept if the chunk ends there.
{
  m = split($0, part, "\007"); open = 0
  for (i = 1; i <= m; i++) {
    p = part[i]; open = 0
    while ((j = index(p, "\033]")) > 0) {
      rest = substr(p, j + 2); e = index(rest, "\033\\")
      if (e) { osc(substr(rest, 1, e - 1)); p = substr(rest, e + 2); continue }
      open = 1; break
    }
    if (i < m) { if (open) osc(rest); else print "bell" }
  }
  keep = open ? length(p) - j + 1 : 0
}
END { if (keep) print "keep " keep }
