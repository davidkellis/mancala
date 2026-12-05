import copy


class Board:
    def __init__(self):
        self.reset_for_new_game()

    def setup_board(self, board_slot_states):
        self.slots = board_slot_states

    def clone(self):
        return copy.deepcopy(self)

    def empty_slot(self, slot):
        self.slots[slot] = 0

    def get_slot(self, slot):
        return self.slots[slot]

    def pick_up_all_marbles_from(self, slot):
        marbles = self.slots[slot]
        self.empty_slot(slot)
        return marbles

    def put_marble_in(self, slot):
        self.slots[slot] += 1
        return self.slots[slot]

    def reset_for_new_game(self):
        self.slots = ([4] * 6) + [0] + ([4] * 6) + [0]

    def to_string(self):
        return f'{self.slots[0:7]} {self.slots[7:14]}'


class PlayerStrategy:
    def __init__(self, sequence_of_next_new_start_slots):
        self.next_new_start_slots = sequence_of_next_new_start_slots.copy()

    def get_next_start_slot(self):
        if len(self.next_new_start_slots) > 0:
            return self.next_new_start_slots.pop(0)
        return None


class Player:
    def __init__(self, board, strategy):
        self.board = board
        self.strategy = strategy

    def get_score(self):
        return self.board.get_slot(6)

    INVALID_MOVE_NO_MARBLES_TO_PICK_UP = 'INVALID_MOVE_NO_MARBLES_TO_PICK_UP'
    INVALID_MOVE_CANNOT_PICK_UP_HOME_SLOT = 'INVALID_MOVE_CANNOT_PICK_UP_HOME_SLOT'

    # returns:
    # 1. INVALID_MOVE_CANNOT_PICK_UP_HOME_SLOT if told to pick up the player's home slot
    # 2. INVALID_MOVE_NO_MARBLES_TO_PICK_UP if told to pick up a slot with 0 marbles in it
    # 3. the position of the last slot that we put a marble into
    def pick_up_slot_and_play_hand(self, slot):
        if slot == 6:
            return Player.INVALID_MOVE_CANNOT_PICK_UP_HOME_SLOT
        m = self.board.pick_up_all_marbles_from(slot)
        if m == 0:
            return Player.INVALID_MOVE_NO_MARBLES_TO_PICK_UP
        while m > 0:
            slot = slot+1
            if slot == 13:
                slot = 0
            self.board.put_marble_in(slot)
            m = m-1
        return slot

    UNKNOWN_PICK_UP_SLOT = 'UNKNOWN_PICK_UP_SLOT'
    PLAY_ANOTHER_TURN = 'PLAY_ANOTHER_TURN'

    # returns:
    # 1. UNKNOWN_PICK_UP_SLOT if we can't figure out which slot to pick up
    # 2. INVALID_MOVE_CANNOT_PICK_UP_HOME_SLOT if told to pick up the player's home slot
    # 3. INVALID_MOVE_NO_MARBLES_TO_PICK_UP if told to pick up a slot with 0 marbles in it
    # 4. PLAY_ANOTHER_TURN if we need to play again because we put our last piece down on our home slot/bin
    # 5. The position of the last slot that we put a marble into
    def pick_up_slot_and_play_hands_until_blocked(self, slot=None):
        if slot is None:
            slot = self.strategy.get_next_start_slot()
        if slot is None:
            return Player.UNKNOWN_PICK_UP_SLOT
        last_slot = self.pick_up_slot_and_play_hand(slot)
        if last_slot in {Player.INVALID_MOVE_CANNOT_PICK_UP_HOME_SLOT, Player.INVALID_MOVE_NO_MARBLES_TO_PICK_UP}:
            return last_slot
        elif last_slot == 6:
            return Player.PLAY_ANOTHER_TURN
        elif self.board.get_slot(last_slot) > 1:
            return self.pick_up_slot_and_play_hands_until_blocked(last_slot)
        else:
            return last_slot

    def play_turn(self, slot=None):
        last_slot = self.pick_up_slot_and_play_hands_until_blocked(slot)
        if last_slot in {Player.UNKNOWN_PICK_UP_SLOT, Player.INVALID_MOVE_CANNOT_PICK_UP_HOME_SLOT, Player.INVALID_MOVE_NO_MARBLES_TO_PICK_UP}:
            return last_slot
        elif last_slot == Player.PLAY_ANOTHER_TURN:
            start_slot = self.strategy.get_next_start_slot()
            if start_slot is None:
                return Player.UNKNOWN_PICK_UP_SLOT
            return self.play_turn(start_slot)
        else:
            return last_slot


def play_all_alternatives_for_branch(move_sequence_prefix, board, player, slot, findings):
    board = board.clone()
    player = Player(board, player.strategy)

    last_slot = player.pick_up_slot_and_play_hands_until_blocked(slot)
    move_sequence = move_sequence_prefix + [slot]
    if last_slot == Player.PLAY_ANOTHER_TURN:
        for next_slot in range(6):
            play_all_alternatives_for_branch(
                move_sequence, board, player, next_slot, findings)
    else:
        findings.append([move_sequence, last_slot,
                        player.get_score(), board.slots.copy()])


def play_all_alternatives(board, player):
    findings = []
    for slot in range(6):
        play_all_alternatives_for_branch([], board, player, slot, findings)
    return findings


def main():
    board = Board()
    # board.setup_board([1, 0, 0, 2, 1, 2, 15, 0, 1, 0, 1, 0, 0, 25])

    player1 = Player(board, None)
    findings = play_all_alternatives(board, player1)
    print(findings[0])

    sorted_records = sorted(
        findings, key=lambda record: record[2], reverse=True)

    for i in range(5):
        record = sorted_records[i]
        print(record)
        print(f'move sequence: {record[0]}')
        print(f'last slot: {record[1]}')
        print(f'score: {record[2]}')
        print(f'board state: {record[3]}')
        print("-" * 80)

    # all_possible_move_sequences = [[a, b, c, d, e, f, g, h, i, j] for a in range(6) for b in range(
    #     6) for c in range(6) for d in range(6) for e in range(6) for f in range(6) for g in range(6) for h in range(6) for i in range(6) for j in range(6)]

    # scores = []
    # for move_sequence in all_possible_move_sequences:
    #     # player1_strategy = PlayerStrategy([5, 5, 2, 4, 3])
    #     player1_strategy = PlayerStrategy(move_sequence)
    #     player1 = Player(board, player1_strategy)
    #     board.reset_for_new_game()

    #     # for start_slot in range(6):
    #     # player1.play_turn(start_slot)

    #     # print(board.to_string())
    #     # print(player1.pick_up_slot_and_play_hand(0))
    #     # print(player1.play_turn())
    #     player1.play_turn()
    #     scores.append([move_sequence, player1.get_score(), board.to_string()])
    #     # if player1.get_score() == 17:
    #     #     print(f'move sequence: {list(move_sequence)}')
    #     #     print(f'score: {player1.get_score()}')
    #     #     print(f'board state: {board.to_string()}')
    #     #     print("=" * 80)

    # sorted_records = sorted(scores, key=lambda record: record[1], reverse=True)

    # for i in range(20):
    #     record = sorted_records[i]
    #     print(record)
    #     print(f'move sequence: {record[0]}')
    #     print(f'score: {record[1]}')
    #     print(f'board state: {record[2]}')
    #     print("-" * 80)


main()
