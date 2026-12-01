# shux

A terminal multiplexer in shell, for Linux: tabs, workspaces, detach, and the C-b picker of
[fux](https://github.com/gold-silver-copper/fux), with **no terminal emulator of its own**. A
program's bytes go straight to your terminal, so its scrollback, selection, colours, images, links
and Unicode are your terminal's own. Switching tabs replays a pane's log.

    shux start [--close] [PANE] [-- PROGRAM…]   start a pane; print its folder
    shux view [WORKSPACE [KEYS]]               show a workspace's panes as tabs (default: main)
    shux ls [WORKSPACE | -a]                   its panes (or all), a line each (below)
    shux notify PANE [WORDS]                   a notice for the pane, as if its program said it
    shux wait PANE                             wait until the pane's program ends; print its state
    shux close PANE                            close a pane: its folder goes, its program is hung up
    shux dir                                   print the session's folder

PANE is `NAME` (in `main`), `WORKSPACE/NAME`, or `WORKSPACE/` (the first free number); a workspace
is a name in the session, or a folder's path if it begins with `/` or `.`. PROGRAM is your shell
if none is given; `--close` removes the pane when its program ends (the keys start shells so).

## Install

    git clone https://github.com/gold-silver-copper/shux && ln -s "$PWD/shux/shux" ~/.local/bin/shux

It needs bash 5, GNU coreutils, any awk, and util-linux's `script` and `fallocate`: on Debian and
Ubuntu `script` is in bsdutils, always there; on Fedora install `util-linux-script`. The session is
`$XDG_RUNTIME_DIR/shux`, a tmpfs, where `tail -f` is told of output at once (elsewhere, such as
`~/.cache/shux` when there is no `XDG_RUNTIME_DIR`, it looks 20 times a second). The crate on
crates.io is a placeholder for the name.

## Keys

`shux view` writes the default keys to `~/.config/shux/keys` the first time (remove it to get
new ones). They are fux's: C-b shows the picker, the tabs with the chosen one's last lines beside
them, and a key of `C-b.d/` runs on the tab chosen.

| C-b then | |
|---|---|
| `c` | new tab, in the directory of the tab shown |
| `n` `p` `l` `1`–`9` | next, previous, the tab shown before, tab N |
| `,` | rename the tab chosen |
| `x` `y`, `x` `k` | close it, hang up its program |
| `[` | its text in the editor (`$EDITOR`), from its log |
| `w` `g` `s`, tab | the tabs, a grid of their last lines, the workspaces |
| `/` | filter; a name no tab has starts one |
| space | the next tab with a notice (`●`), else an idle one |
| `d` | detach |
| `C-b` | send C-b |

A key is an executable file of its name in the keys folder; a key script is told where it is by
links in its own folder (`pane`, `workspace`, `session`, `keys`, `ctl`) and tells the viewer what
to do by the lines it prints (`pane NAME`, `workspace NAME`, `next`, `prev`, `show DIR`, `quit`,
else a word for the corner), as in fux. Writing those lines to the viewer's FIFO
(`SESSION/.view.X/ctl`) does the same from anywhere.

## A pane is a folder of three

    in     FIFO: what is typed
    out    what the program wrote, every byte (past 64 MiB held, all but its last 8 MiB is punched
           out of the file, which keeps its size and every offset)
    pid    the program's number: its terminal is /proc/PID/fd/0, its process group the same number

and `state` once the program has ended (`exited N`, `killed N`). The rest is read when asked, not
kept: `shux ls` reads a pane's title and last notice from the end of `out` (OSC 0 and 2; OSC 9,
777 and bells) and its directory from /proc, and prints, tab-separated,

    DIR  STATE (runs, exited N, killed N, lost)  NOTICE-AT  NOTICE  TITLE  CWD  SIZE  PID

(NOTICE-AT: the byte in `out` of the last notice; one after a byte you saw is new). Everything
is plain Unix on those three:

    printf 'ls\r' > PANE/in                                type
    tail -f PANE/out                                        watch, in your own terminal
    stty -F "$(readlink /proc/$(cat PANE/pid)/fd/0)" rows 40 cols 120   resize
    kill -HUP -- -$(cat PANE/pid)                           hang up, as a closing terminal does
    printf '\033]9;%s\007' 'look here' >> PANE/out          a notice (`shux notify` does this)
    mv PANE OTHER; rm -r PANE                               rename; close

`script(1)` holds the program's terminal; beside it, every 2 s, a keeper hangs the program up if
the folder was removed, and keeps `out` to its size. Nothing is a server.

## Showing a pane

The viewer sends your terminal what the shown pane's program writes (`tail -f out`). Showing
another pane:
1. resets the modes the last one set (mouse, bracketed paste, cursor keys, keypad, kitty keys,
   the alternate screen) and clears the screen;
2. replays the new pane's `out` from a restart point: for a full-screen program, where it last
   entered the alternate screen or cleared it; for anything else, its last 64 KiB from a line
   start, but never before its last clear or the end of a full-screen program. The replay leaves
   out what asks the terminal something (it would answer again, into the program), bells,
   notifications and clipboard sets;
3. sets again the modes the pane set before the restart point.

`tools/test/run` checks this against ground truth: the same program run in fux, whose emulator
draws the screen, compared row by row (a shell, vi, less), with typing latency, a flood, modes,
queries, the picker, closing and rotation.

## What it does not do

- It does not know what is on a hidden pane's screen: switching to it replays its log, which
  comes out right for the programs tested, but is no promise for every full-screen program. A
  full-screen program with more than 2 MiB since its restart point is replayed from its last
  256 KiB and asked to draw again (a resize), which an ncurses program may do only in part.
- Your terminal's scrollback after a switch is the pane's last 64 KiB.
- Previews are text: a full-screen program's come out as the text it drew, in order.
- A word in the corner stays until the pane draws over it.
- Keys typed into a program that reads none block the viewer once 64 KiB wait in its FIFO.
- A program that ignores a hangup outlives `close`, as it would a closed terminal.
- Linux only.
