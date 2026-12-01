# strip.awk: the last lines of a pane's output as plain text, for previews (`shown/screen`): escape
# sequences out, a carriage return's overwrite kept, other control characters out. -v keep=N lines.
# Portable awk, run with LC_ALL=C. A full-screen program's output comes out as what it drew, in order.
{
  sub(/\r+$/, "")
  gsub(/\033\][^\007\033]*(\007|\033\\)/, "")          # OSC
  gsub(/\033P[^\033]*\033\\/, "")                       # DCS
  gsub(/\033\[[0-?]*[ -\/]*[@-~]/, "")                  # CSI
  gsub(/\033[()*+][0-9A-Za-z]/, "")                      # charset designations
  gsub(/\033./, "")                                     # anything else after ESC
  n = split($0, part, "\r"); line = part[n]              # what a carriage return wrote over
  gsub(/[\001-\010\013-\037\177]/, "", line)
  ring[NR % keep] = line
}
END { first = NR - keep + 1; if (first < 1) first = 1; for (i = first; i <= NR; i++) print ring[i % keep] }
