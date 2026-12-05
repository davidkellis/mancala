class Board:
    def __init__(self):
        self.reset_for_new_game()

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

    def pick_up_and_play_hand(self, slot):
        m = self.board.pick_up_all_marbles_from(slot)
        while m > 0:
            slot = slot+1
            if slot == 13:
                slot = 0
            self.board.put_marble_in(slot)
            m = m-1
        return slot

    def play_turn(self, slot=None):
        if slot is None:
            slot = self.strategy.get_next_start_slot()
        if slot is None:
            return None
        last_slot = self.pick_up_and_play_hand(slot)
        if last_slot == 6:
            start_slot = self.strategy.get_next_start_slot()
            if start_slot is None:
                return None
            return self.play_turn(start_slot)
        elif self.board.get_slot(last_slot) > 1:
            return self.play_turn(last_slot)
        else:
            return last_slot


def main():
    board = Board()

    # all_possible_move_sequences = [[a, b, c, d, e, f] for a in range(6) for b in range(
    #     6) for c in range(6) for d in range(6) for e in range(6) for f in range(6)]

    # all_possible_move_sequences = [[a, b, c, d, e, f, g] for a in range(6) for b in range(
    #     6) for c in range(6) for d in range(6) for e in range(6) for f in range(6) for g in range(6)]

    # all_possible_move_sequences = [[a, b, c, d, e, f, g, h] for a in range(6) for b in range(
    #     6) for c in range(6) for d in range(6) for e in range(6) for f in range(6) for g in range(6) for h in range(6)]

    # all_possible_move_sequences = [[a, b, c, d, e, f, g, h, i] for a in range(6) for b in range(
    #     6) for c in range(6) for d in range(6) for e in range(6) for f in range(6) for g in range(6) for h in range(6) for i in range(6)]

    all_possible_move_sequences = [[a, b, c, d, e, f, g, h, i, j] for a in range(6) for b in range(
        6) for c in range(6) for d in range(6) for e in range(6) for f in range(6) for g in range(6) for h in range(6) for i in range(6) for j in range(6)]

    scores = []
    for move_sequence in all_possible_move_sequences:
        # player1_strategy = PlayerStrategy([5, 5, 2, 4, 3])
        player1_strategy = PlayerStrategy(move_sequence)
        player1 = Player(board, player1_strategy)
        board.reset_for_new_game()

        # for start_slot in range(6):
        # player1.play_turn(start_slot)

        # print(board.to_string())
        # print(player1.pick_up_and_play_hand(0))
        # print(player1.play_turn())
        player1.play_turn()
        scores.append([move_sequence, player1.get_score(), board.to_string()])
        # if player1.get_score() == 17:
        #     print(f'move sequence: {list(move_sequence)}')
        #     print(f'score: {player1.get_score()}')
        #     print(f'board state: {board.to_string()}')
        #     print("=" * 80)

    sorted_records = sorted(scores, key=lambda record: record[1], reverse=True)

    for i in range(20):
        record = sorted_records[i]
        print(record)
        print(f'move sequence: {record[0]}')
        print(f'score: {record[1]}')
        print(f'board state: {record[2]}')
        print("-" * 80)


main()
