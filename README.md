# Mancala

A two-player Mancala game that runs in the terminal, plus a few scripts that
search for the best single turn.

## Play the game

```bash
python3 mancala_tui.py
```

```
                               MANCALA
                   6     5     4     3     2     1
          +---+ +-----+-----+-----+-----+-----+-----+ +---+
          | 0 | |  5  |  5  |  5  |  0  |  5  |  5  | | 2 |
          |   | +-----+-----+-----+-----+-----+-----+ |   |
          |P2 | +-----+-----+-----+-----+-----+-----+ |P1 |
          |   | |  5  |  0  |  5  |  5  |  5  |  1  | |   |
          +---+ +-----+-----+-----+-----+-----+-----+ +---+
                 1 +1    2   3 +41 4 +1  5 +1  6 +38
          > Player 1: 2                       Player 2: 0  
          Player 1 earned another pick.
          Best: 3 +41  6 +38  1 +1  4 +1  5 +1
      Left/Right move  Enter pick  1-6 pick  n new game  q quit
      b back one pick   r redo the pick   f fast mode: off
```

Player 1's pits are the bottom row and Player 1 goes first. The two players
take turns at the same keyboard.

You need Python 3 and nothing else on Linux or macOS. On Windows, install the
`curses` module first with `pip install windows-curses`. The terminal must be
at least 60 columns by 17 rows.

### The board

![The game at the start: Player 1's pits on the bottom row, each with its points, and the cursor on the best pit](docs/screenshot-opening.png)

- The boxes in the middle are the pits. The tall boxes at each end are the
  homes, which hold each player's score.
- The highlighted pit is the cursor. The `>` or `<` marker shows whose turn it is.
- Pit numbers count from each player's own left, so they read 1 to 6 along
  the bottom and 6 to 1 along the top.
- The two lines under the scores explain what is happening.
- The last two lines list the keys.

### Keys

| Key | What it does |
| --- | --- |
| `Left` / `Right` (or `h` / `l`) | Move the highlighted cursor along your row |
| `Enter` or `Space` | Pick up the highlighted pit |
| `1` to `6` | Pick up that pit by its number |
| `b` | Go back one bucket pick; press again for the pick before |
| `r` | Redo a pick you went back from |
| `f` | Switch fast mode on or off |
| `n` | Start a new game |
| `q`, `Esc` or `Ctrl-C` | Quit |

`b` and `r` work one bucket pick at a time. A single turn can be several
picks, because landing in your own home earns another one, and `b` steps back
through them one by one. After going back you can pick a different pit. If
you then make a new pick, there is nothing left to redo.

![Mid-game, after going back one pick: the board is restored and the message says which pick was undone](docs/screenshot-midgame.png)

### Best-move hints

Each time you choose, every pit you may pick shows `+points`: how many marbles
that pick adds to your home by the end of your turn. The pits are also listed
best first on the `Best:` line. The best three pits stand out in colour: the
best in yellow, the second in bold cyan and the third in cyan.

The points assume you make the best use of any extra picks. They do not
account for what your opponent does in reply.

The cursor starts on the best pit, so pressing `Enter` plays it. Because the
cursor is drawn as a highlighted block, the best pit's yellow shows once you
move the cursor off it.

### Options

| Option | Effect |
| --- | --- |
| `--fast` | Start with the marble animation off. `f` switches it during play |
| `--no-hints` | Hide the `+points` marks. The cursor still starts on the best pit |
| `--marbles N` | Start with N marbles in each pit instead of 4 |

```bash
python3 mancala_tui.py --fast --marbles 6
```

## Rules

- On your turn, pick up all the marbles in one of your pits and sow them one
  at a time into the following slots, moving counter-clockwise. Your own home
  is sown. Your opponent's home is skipped.
- If your last marble lands in your home, you pick again.
- If your last marble lands in a pit that now holds more than one marble, you
  pick up that pit and keep sowing. If it lands alone, your turn ends.
- When a player has no marbles left in their pits, the game ends. The other
  player moves the marbles left in their pits into their home, and the player
  with the most marbles wins.

With these rules Player 1 can win the game in the first turn. Playing nothing
but the best move from the opening board gives a 34-pick turn that ends the
game at 46 to 2.

## The other scripts

`bot.py`, `botv1.py` and `bot_original_kids_and_david.py` are earlier
experiments with the same rules. They do not take input. Each one plays
Player 1's first turn from the opening board in every possible way and prints
the highest-scoring results.

```bash
python3 bot.py
```

`bot_original_kids_and_david.py` tries every ten-pick sequence, which is
about 60 million games, so it is slow.
