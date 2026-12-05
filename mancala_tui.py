#!/usr/bin/env python3
"""Two-player Mancala, played in a terminal user interface (TUI).

Run it with:  python3 mancala_tui.py

Rules (the same as bot.py, extended to two players):
  * Each player has 6 pits and a home. Player 1's pits are the bottom row
    (slots 0-5) with their home on the right (slot 6). Player 2's pits are
    the top row (slots 7-12) with their home on the left (slot 13).
  * On your turn, pick up all the marbles in one of your pits and sow them
    one at a time into the following slots, counter-clockwise. Your own home
    is sown; your opponent's home is skipped.
  * If the last marble lands in your home, you pick again.
  * If the last marble lands in a pit that now holds more than one marble,
    pick that pit up and keep sowing. If it lands alone, your turn ends.
  * When a player has no marbles left in their pits, the game ends and the
    other player moves all the marbles left in their pits into their home.
    The player with the most marbles in their home wins.

Hints: while you are choosing, your pits are ranked by the points they
score this turn, best first: every pit shows "+points", and the best
three are coloured (best underlined). The cursor starts on the best one,
so Enter plays it. Points assume you use any extra picks well; they
ignore what the opponent does in reply. Turn the marks off with
--no-hints (the cursor still starts on the best move).

Keys:
  Left/Right or h/l  move the cursor        Enter or Space  pick the pit
  1-6                pick a pit by number   n               new game
  b                  back to just before the last bucket pick; press again
                     for the pick before, even within the same turn
  r                  redo a pick that was undone
  f                  switch fast mode (no marble animation) on or off
  q or Esc           quit
"""
import argparse
import curses

PLAYER_1 = 1
PLAYER_2 = 2
PITS_PER_PLAYER = 6

DROP_DELAY_MS = 120

PIT_WIDTH = 6
HOME_WIDTH = 5
PITS_WIDTH = PITS_PER_PLAYER * PIT_WIDTH + 1
BOARD_WIDTH = HOME_WIDTH + 1 + PITS_WIDTH + 1 + HOME_WIDTH
SCREEN_ROWS = 17
SCREEN_COLS = 60


def other(player):
    return PLAYER_2 if player == PLAYER_1 else PLAYER_1


def home_of(player):
    return 6 if player == PLAYER_1 else 13


def pits_of(player):
    return range(0, 6) if player == PLAYER_1 else range(7, 13)


def owner_of(slot):
    return PLAYER_1 if slot < 7 else PLAYER_2


class Game:
    """The rules of the game. Knows nothing about the screen."""

    PICK = 'pick'          # (kind, player, slot, marbles picked up)
    DROP = 'drop'          # (kind, player, slot the marble went into)
    LANDED = 'landed'      # (kind, player, last slot, outcome)
    CHOOSE = 'choose'      # (kind, player) - send() back the next slot to pick

    EXTRA_TURN = 'extra_turn'
    RELAY = 'relay'
    TURN_OVER = 'turn_over'
    NO_MOVES = 'no_moves'

    def __init__(self, marbles_per_pit=4):
        self.slots = [marbles_per_pit] * 6 + [0] + [marbles_per_pit] * 6 + [0]
        self.current_player = PLAYER_1
        self.winner = None
        self.history = []

    def score(self, player):
        return self.slots[home_of(player)]

    def pit_number(self, slot):
        """The pit as that player sees it, 1-6 from their left."""
        return slot + 1 if slot < 6 else slot - 6

    def slot_for(self, player, pit_number):
        """The slot of `player`'s pit number `pit_number` (the inverse of pit_number)."""
        return pit_number - 1 if player == PLAYER_1 else PITS_PER_PLAYER + pit_number

    def has_marbles(self, player):
        return any(self.slots[slot] for slot in pits_of(player))

    def legal_moves(self):
        if self.winner is not None:
            return []
        return [slot for slot in pits_of(self.current_player) if self.slots[slot] > 0]

    def next_slot(self, slot, player):
        """The next slot sown into, skipping the opponent's home."""
        slot = (slot + 1) % 14
        if slot == home_of(other(player)):
            slot = (slot + 1) % 14
        return slot

    def pick_up(self, slots, slot):
        """Empty `slot` and return how many marbles were in it."""
        marbles = slots[slot]
        slots[slot] = 0
        return marbles

    def sow(self, slots, first_slot, marbles, player):
        """Sow `marbles` one at a time from after `first_slot`. Yields each
        slot sown into and, when finished, returns the last slot sown into."""
        last_slot = first_slot
        for _ in range(marbles):
            last_slot = self.next_slot(last_slot, player)
            slots[last_slot] += 1
            yield last_slot
        return last_slot

    def hand_outcome(self, slots, player, last_slot):
        """What happens after a hand's last marble lands in `last_slot`."""
        if last_slot == home_of(player):
            if any(slots[slot] for slot in pits_of(player)):
                return Game.EXTRA_TURN
            return Game.NO_MOVES
        if slots[last_slot] > 1:
            return Game.RELAY
        return Game.TURN_OVER

    def play_turn(self, first_slot):
        """Play one whole turn, yielding events as it goes.

        Whenever the player earns another pick, yields CHOOSE; the caller
        sends back the slot to pick (or None to abandon the turn).
        """
        player = self.current_player
        slot = first_slot
        self.history.append((player, slot))
        while True:
            marbles = self.pick_up(self.slots, slot)
            yield (Game.PICK, player, slot, marbles)

            last_slot = None
            for last_slot in self.sow(self.slots, slot, marbles, player):
                yield (Game.DROP, player, last_slot)

            outcome = self.hand_outcome(self.slots, player, last_slot)
            yield (Game.LANDED, player, last_slot, outcome)

            if outcome == Game.RELAY:
                slot = last_slot
            elif outcome == Game.EXTRA_TURN:
                slot = yield (Game.CHOOSE, player)
                if slot is None:
                    return
                self.history.append((player, slot))
            else:
                break
        self.end_turn()

    def best_turn_gain(self, slot):
        """The most marbles that picking `slot` now can add to the current
        player's home by the end of this turn.

        Every way of using extra picks is tried and the best is kept. The
        opponent is assumed not to move, so this says nothing about the reply.
        """
        player = self.current_player
        home = home_of(player)
        before = self.slots[home]
        best = 0
        pending = [(self.slots.copy(), slot)]
        while pending:
            slots, start = pending.pop()
            marbles = self.pick_up(slots, start)
            last_slot = list(self.sow(slots, start, marbles, player))[-1]
            outcome = self.hand_outcome(slots, player, last_slot)
            if outcome == Game.RELAY or outcome == Game.EXTRA_TURN:
                # The turn goes on, so nothing is swept yet.
                if outcome == Game.RELAY:
                    pending.append((slots, last_slot))
                else:
                    pending.extend((slots.copy(), option) for option in pits_of(player)
                                   if slots[option] > 0)
                continue
            if not any(slots[pit] for pit in pits_of(other(player))):
                # The opponent cannot answer, so the game ends and the
                # marbles left in the pits are swept into the homes.
                slots = slots.copy()
                self.sweep(slots)
            best = max(best, slots[home] - before)
        return best

    def move_gains(self):
        """{slot: points} for each pit the current player may pick."""
        return {slot: self.best_turn_gain(slot) for slot in self.legal_moves()}

    def snapshot(self):
        """Everything needed to put the game back into this exact state."""
        return (self.slots.copy(), self.current_player, self.winner, self.history.copy())

    def restore(self, snapshot):
        slots, current_player, winner, history = snapshot
        self.slots = slots.copy()
        self.current_player = current_player
        self.winner = winner
        self.history = history.copy()

    def end_turn(self):
        self.current_player = other(self.current_player)
        if not self.has_marbles(self.current_player):
            self.finish()

    def sweep(self, slots):
        """Move every marble left in the pits into its owner's home."""
        for player in (PLAYER_1, PLAYER_2):
            for slot in pits_of(player):
                slots[home_of(player)] += slots[slot]
                slots[slot] = 0

    def finish(self):
        self.sweep(self.slots)
        if self.score(PLAYER_1) > self.score(PLAYER_2):
            self.winner = PLAYER_1
        elif self.score(PLAYER_2) > self.score(PLAYER_1):
            self.winner = PLAYER_2
        else:
            self.winner = 0


class Tui:
    QUIT = 'quit'
    NEW_GAME = 'new_game'
    UNDO = 'undo'
    REDO = 'redo'
    ENTER_KEYS = (10, 13, curses.KEY_ENTER)

    HINT_COUNT = PITS_PER_PLAYER   # pits are ranked best first; all of them are shown

    def __init__(self, marbles_per_pit=4, drop_delay_ms=DROP_DELAY_MS, hints=True):
        self.marbles_per_pit = marbles_per_pit
        self.fast = drop_delay_ms == 0
        self.drop_delay_ms = drop_delay_ms
        self.hints = hints
        self.ranked = []      # [(slot, points)] for the best moves, while choosing
        self.note = ''        # shown once, e.g. after going back a pick
        self.repaint = False  # redraw every cell on the next draw
        self.undo_stack = []  # (snapshot, player, slot, extra?) from before each pick played
        self.redo_stack = []  # picks undone, ready to be redone
        self.stdscr = None
        self.attrs = {
            'normal': curses.A_NORMAL,
            'title': curses.A_BOLD,
            'active': curses.A_BOLD,
            'cursor': curses.A_BOLD | curses.A_REVERSE,
            'flash': curses.A_REVERSE,
            'home1': curses.A_BOLD,
            'home2': curses.A_BOLD,
            'rank1': curses.A_BOLD | curses.A_UNDERLINE,
            'rank2': curses.A_BOLD,
            'rank3': curses.A_NORMAL,
            'rank4': curses.A_NORMAL,
            'rank5': curses.A_NORMAL,
            'rank6': curses.A_NORMAL,
        }
        self.cursor = None
        self.flash = None
        self.in_hand = 0
        self.messages = []

    def setup(self):
        try:
            curses.curs_set(0)
        except curses.error:
            pass
        self.stdscr.keypad(True)
        if curses.has_colors():
            try:
                curses.use_default_colors()
                curses.init_pair(1, curses.COLOR_CYAN, -1)
                curses.init_pair(2, curses.COLOR_YELLOW, -1)
                curses.init_pair(3, curses.COLOR_GREEN, -1)
                curses.init_pair(4, curses.COLOR_MAGENTA, -1)
                curses.init_pair(5, curses.COLOR_WHITE, -1)
                self.attrs['active'] = curses.A_BOLD | curses.color_pair(1)
                self.attrs['cursor'] = curses.A_BOLD | curses.A_REVERSE
                self.attrs['flash'] = curses.A_REVERSE | curses.color_pair(2)
                self.attrs['home1'] = curses.A_BOLD | curses.color_pair(3)
                self.attrs['home2'] = curses.A_BOLD | curses.color_pair(4)
                self.attrs['title'] = curses.A_BOLD | curses.color_pair(5)
                self.attrs['rank1'] = curses.A_BOLD | curses.A_UNDERLINE | curses.color_pair(2)
                self.attrs['rank2'] = curses.A_BOLD | curses.color_pair(1)
                self.attrs['rank3'] = curses.color_pair(1)
            except curses.error:
                pass

    def run(self, stdscr):
        self.stdscr = stdscr
        self.setup()
        while True:
            if self.play_game(Game(self.marbles_per_pit)) == Tui.QUIT:
                return

    def play_game(self, game):
        self.undo_stack = []
        self.redo_stack = []
        self.note = ''
        while True:
            # A command is a pit to pick, or something else to do instead.
            if game.winner is None:
                command = self.choose_slot(game, f"Player {game.current_player}: choose a pit.")
            else:
                command = self.show_result(game)
            if command in (Tui.QUIT, Tui.NEW_GAME):
                return command
            if command in (Tui.UNDO, Tui.REDO):
                self.step_history(game, command == Tui.UNDO)
                continue
            if game.winner is not None:
                continue
            self.remember_pick(game, game.current_player, command, is_extra=False)
            command = self.run_turn(game, command)
            if command in (Tui.UNDO, Tui.REDO):
                self.step_history(game, command == Tui.UNDO)

    def remember_pick(self, game, player, slot, is_extra):
        """Save the board as it is just before a pick, so it can be returned to."""
        self.undo_stack.append((game.snapshot(), player, slot, is_extra))
        self.redo_stack = []

    def step_history(self, game, back):
        """Go back to just before the last bucket pick, or forward past it again."""
        if back:
            source, target = self.undo_stack, self.redo_stack
            gone, missing = "Back to before Player {0}'s {1} of pit {2}.", "Nothing to go back to."
        else:
            source, target = self.redo_stack, self.undo_stack
            gone, missing = "Forward again: Player {0} has {1} pit {2}.", "No undone pick to redo."
        if not source:
            self.note = missing
            return
        snapshot, player, slot, is_extra = source.pop()
        target.append((game.snapshot(), player, slot, is_extra))
        game.restore(snapshot)
        self.ranked = []
        # Colours can change on pits whose marble count did not, so repaint everything.
        self.repaint = True
        pick = 'extra pick' if is_extra else 'pick'
        done = 'made an extra pick of' if is_extra else 'picked'
        self.note = gone.format(player, pick if back else done, game.pit_number(slot))

    # ----- input -----

    def pit_order(self, player):
        """The player's pits from screen left to screen right."""
        pits = list(pits_of(player))
        return pits if player == PLAYER_1 else pits[::-1]

    def try_pick(self, game, slot):
        if slot in game.legal_moves():
            return slot
        self.messages = ["That pit is empty - pick one with marbles."]
        return None

    def choose_slot(self, game, prompt):
        """Let the current player pick a pit. Returns a slot, NEW_GAME or QUIT."""
        order = self.pit_order(game.current_player)
        gains = game.move_gains()
        self.ranked = sorted(gains.items(), key=lambda item: (-item[1], item[0]))
        # Start the cursor on the best move, so Enter plays it.
        self.cursor = self.ranked[0][0] if self.ranked else order[0]
        self.prompt = prompt
        self.show_choice(game)
        while True:
            self.draw(game)
            key = self.stdscr.getch()
            if key in (curses.KEY_LEFT, ord('h'), ord('H')):
                step = -1
            elif key in (curses.KEY_RIGHT, ord('l'), ord('L')):
                step = 1
            elif key in Tui.ENTER_KEYS + (ord(' '),):
                pick = self.try_pick(game, self.cursor)
                if pick is not None:
                    return pick
                continue
            elif ord('1') <= key <= ord(str(PITS_PER_PLAYER)):
                picked_number = key - ord('0')
                pick = self.try_pick(game, game.slot_for(game.current_player, picked_number))
                if pick is not None:
                    return pick
                continue
            elif key in (ord('n'), ord('N')):
                return Tui.NEW_GAME
            elif key in (ord('b'), ord('B')):
                return Tui.UNDO
            elif key in (ord('r'), ord('R')):
                return Tui.REDO
            elif key in (ord('f'), ord('F')):
                self.set_fast(not self.fast, game)
                continue
            elif key in (ord('q'), ord('Q'), 27):
                return Tui.QUIT
            else:
                continue
            index = order.index(self.cursor)
            self.cursor = order[max(0, min(len(order) - 1, index + step))]

    def show_choice(self, game):
        """The lines under the board while a player is choosing."""
        self.messages = [self.prompt]
        if self.note:
            self.messages.append(self.note)
            self.note = ''
        if self.hints:
            self.ranked = self.ranked[:Tui.HINT_COUNT]
            if self.ranked:
                self.messages.append('Best: ' + '  '.join(
                    f'{game.pit_number(slot)} +{points}' for slot, points in self.ranked))
        else:
            self.ranked = []

    def set_fast(self, fast, game):
        """Fast mode skips the one-marble-at-a-time animation."""
        self.fast = fast
        self.drop_delay_ms = 0 if fast else DROP_DELAY_MS
        self.note = f"Fast mode is now {'on' if fast else 'off'}."
        if game.winner is None:
            self.show_choice(game)
        else:
            self.messages = [self.messages[0], self.note]

    def show_result(self, game):
        score_1 = game.score(PLAYER_1)
        score_2 = game.score(PLAYER_2)
        if game.winner == PLAYER_1:
            result = f"Player 1 wins {score_1} to {score_2}!"
        elif game.winner == PLAYER_2:
            result = f"Player 2 wins {score_2} to {score_1}!"
        else:
            result = f"It's a tie, {score_1} all."
        self.messages = [f"Game over! {result}",
                         "n: play again    b: back one pick    q: quit"]
        while True:
            self.draw(game)
            key = self.stdscr.getch()
            if key in (ord('n'), ord('N')):
                return Tui.NEW_GAME
            if key in (ord('b'), ord('B')):
                return Tui.UNDO
            if key in (ord('r'), ord('R')):
                return Tui.REDO
            if key in (ord('f'), ord('F')):
                self.set_fast(not self.fast, game)
            if key in (ord('q'), ord('Q'), 27) or key in Tui.ENTER_KEYS:
                return Tui.QUIT

    # ----- playing a turn -----

    def describe_slot(self, game, slot):
        if slot == home_of(PLAYER_1):
            return "Player 1's home"
        if slot == home_of(PLAYER_2):
            return "Player 2's home"
        return f"Player {owner_of(slot)}'s pit {game.pit_number(slot)}"

    def add_message(self, text):
        self.messages = (self.messages + [text])[-2:]

    def run_turn(self, game, slot):
        """Animate one turn. Returns None, or NEW_GAME/QUIT if abandoned."""
        self.cursor = None
        self.flash = None
        self.ranked = []
        self.note = ''
        events = game.play_turn(slot)
        try:
            event = next(events)
            while True:
                kind = event[0]
                if kind == Game.PICK:
                    _, player, picked, marbles = event
                    self.in_hand = marbles
                    self.flash = None
                    self.messages = [
                        f"Player {player} picks up {marbles} from pit {game.pit_number(picked)}."]
                elif kind == Game.DROP:
                    self.in_hand -= 1
                    self.flash = event[2]
                    self.draw(game)
                    if self.drop_delay_ms:
                        curses.napms(self.drop_delay_ms)
                elif kind == Game.LANDED:
                    _, player, target, outcome = event
                    self.in_hand = 0
                    self.flash = None
                    if outcome == Game.EXTRA_TURN:
                        self.add_message(f"Player {player} landed in their home - go again!")
                    elif outcome == Game.RELAY:
                        self.add_message(
                            f"Landed on {game.slots[target]} in {self.describe_slot(game, target)}"
                            " - pick up and keep sowing!")
                    elif outcome == Game.NO_MOVES:
                        self.add_message(f"Player {player} has no marbles left to pick up.")
                    else:
                        self.add_message(
                            f"Landed alone in {self.describe_slot(game, target)} - turn over.")
                elif kind == Game.CHOOSE:
                    self.draw(game)
                    choice = self.choose_slot(game, f"Player {event[1]} earned another pick.")
                    if choice in (Tui.QUIT, Tui.NEW_GAME, Tui.UNDO, Tui.REDO):
                        return choice
                    self.remember_pick(game, event[1], choice, is_extra=True)
                    self.cursor = None
                    event = events.send(choice)
                    continue
                self.draw(game)
                event = next(events)
        except StopIteration:
            return None
        finally:
            events.close()

    # ----- drawing -----

    def put(self, y, x, text, attr=curses.A_NORMAL):
        rows, cols = self.stdscr.getmaxyx()
        if y < 0 or y >= rows or x < 0 or x >= cols:
            return
        try:
            self.stdscr.addstr(y, x, text[:cols - x - 1], attr)
        except curses.error:
            pass

    def slot_attr(self, game, slot):
        if slot == self.flash:
            return self.attrs['flash']
        if slot == self.cursor:
            return self.attrs['cursor']
        for rank, (hinted, _) in enumerate(self.ranked, start=1):
            if slot == hinted:
                return self.attrs[f'rank{rank}']
        if (game.winner is None and self.in_hand == 0
                and slot in pits_of(game.current_player) and game.slots[slot] > 0):
            return self.attrs['active']
        return self.attrs['normal']

    def draw(self, game):
        scr = self.stdscr
        if self.repaint:
            scr.clearok(True)
            self.repaint = False
        scr.erase()
        rows, cols = scr.getmaxyx()
        if rows < SCREEN_ROWS or cols < SCREEN_COLS:
            self.put(0, 0, "Terminal too small.", self.attrs['title'])
            self.put(1, 0, f"Need {SCREEN_COLS}x{SCREEN_ROWS}, have {cols}x{rows}.")
            self.put(2, 0, "Press q to quit.")
            scr.refresh()
            return

        top = (rows - SCREEN_ROWS) // 2
        left = (cols - BOARD_WIDTH) // 2
        pits_left = left + HOME_WIDTH + 1

        def pit_x(column):
            return pits_left + column * PIT_WIDTH

        def box_text(y, x, width, text, attr):
            self.put(y, x + 1, f'{text:^{width - 2}}', attr)

        self.put(top, max(0, (cols - 7) // 2), 'MANCALA', self.attrs['title'])

        # Pits: player 2's on top (slot 12 on the left), player 1's on the bottom.
        # Each pit box is one column wider than the spacing, so neighbours share an edge.
        # The homes run the full height of both rows of pits.
        boxes = []
        top_row = top + 3
        bottom_row = top + 6
        home_right = left + BOARD_WIDTH - HOME_WIDTH
        for column in range(PITS_PER_PLAYER):
            boxes.append((top_row, pit_x(column), PIT_WIDTH + 1, 3))
            boxes.append((bottom_row, pit_x(column), PIT_WIDTH + 1, 3))
        boxes.append((top_row, left, HOME_WIDTH, 6))
        boxes.append((top_row, home_right, HOME_WIDTH, 6))
        for y, x, width, height in boxes:
            self.put(y, x + 1, '-' * (width - 2))
            self.put(y + height - 1, x + 1, '-' * (width - 2))
            for line in range(y, y + height):
                self.put(line, x, '|')
                self.put(line, x + width - 1, '|')
        for y, x, width, height in boxes:
            self.put(y, x, '+')
            self.put(y, x + width - 1, '+')
            self.put(y + height - 1, x, '+')
            self.put(y + height - 1, x + width - 1, '+')

        for column in range(PITS_PER_PLAYER):
            slot_top = 12 - column
            slot_bottom = column
            box_text(top_row + 1, pit_x(column), PIT_WIDTH + 1,
                     game.slots[slot_top], self.slot_attr(game, slot_top))
            box_text(bottom_row + 1, pit_x(column), PIT_WIDTH + 1,
                     game.slots[slot_bottom], self.slot_attr(game, slot_bottom))
            # Pit numbers count from each player's own left. Best moves show their points.
            self.put(top + 2, pit_x(column) + PIT_WIDTH // 2, str(6 - column))
            self.put(top + 9, pit_x(column) + PIT_WIDTH // 2, str(column + 1))
        if self.ranked:
            points = {slot: f'+{points}' for slot, points in self.ranked}
            for column in range(PITS_PER_PLAYER):
                for slot, label_row in ((12 - column, top + 2), (column, top + 9)):
                    if slot in points:
                        label = f'{game.pit_number(slot)} {points[slot]}'
                        self.put(label_row, pit_x(column) + 1, label, self.slot_attr(game, slot))

        box_text(top_row + 1, left, HOME_WIDTH, game.slots[13], self.slot_attr(game, 13))
        box_text(top_row + 3, left, HOME_WIDTH, 'P2', self.attrs['home2'])
        box_text(top_row + 1, home_right, HOME_WIDTH, game.slots[6], self.slot_attr(game, 6))
        box_text(top_row + 3, home_right, HOME_WIDTH, 'P1', self.attrs['home1'])

        # Scores (with a marker on the player whose turn it is), messages and help.
        line = top + 11
        marker = '> ' if game.current_player == PLAYER_1 and game.winner is None else '  '
        self.put(line, left, f'{marker}Player 1: {game.score(PLAYER_1)}', self.attrs['home1'])
        marker = ' <' if game.current_player == PLAYER_2 and game.winner is None else '  '
        text = f'Player 2: {game.score(PLAYER_2)}{marker}'
        self.put(line, left + BOARD_WIDTH - len(text), text, self.attrs['home2'])
        if self.in_hand:
            text = f'in hand: {self.in_hand}'
            self.put(line, left + BOARD_WIDTH - len(text), text, self.attrs['active'])
        for index, message in enumerate(self.messages[-3:]):
            self.put(line + 1 + index, left, message)
        help_left = max(0, left - 4)
        self.put(top + 15, help_left,
                 'Left/Right move  Enter pick  1-6 pick  n new game  q quit')
        self.put(top + 16, help_left,
                 f"b back one pick   r redo the pick   f fast mode: {'on' if self.fast else 'off'}")

        scr.refresh()


def main():
    parser = argparse.ArgumentParser(description='Two-player Mancala in a terminal UI.')
    parser.add_argument('--fast', action='store_true',
                        help='start with the marble-dropping animation off (f switches it in play)')
    parser.add_argument('--marbles', type=int, default=4,
                        help='marbles per pit at the start (default 4)')
    parser.add_argument('--no-hints', action='store_true',
                        help='do not mark the pits with their points')
    args = parser.parse_args()
    delay = 0 if args.fast else DROP_DELAY_MS
    try:
        curses.wrapper(Tui(args.marbles, delay, hints=not args.no_hints).run)
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
