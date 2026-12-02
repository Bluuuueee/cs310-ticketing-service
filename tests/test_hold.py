import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))

import hold

NOW = 1_764_000_000_000


# 5 rows of 10, all available, like the seed
def empty_theater():
    seats = []
    for row_index in range(5):
        row_letter = chr(ord("A") + row_index)
        for seat_num in range(1, 11):
            seats.append({
                "seat_id": f"{row_letter}-{seat_num}",
                "row_index": row_index,
                "seat_num": seat_num,
                "status": "available",
            })
    return seats


def set_status(seats, seat_id, status, hold_expires_at=None):
    for seat in seats:
        if seat["seat_id"] == seat_id:
            seat["status"] = status
            if hold_expires_at is not None:
                seat["hold_expires_at"] = hold_expires_at


class IsFreeTest(unittest.TestCase):
    def test_available(self):
        self.assertTrue(hold.is_free({"status": "available"}, NOW))

    def test_active_hold(self):
        self.assertFalse(hold.is_free({"status": "held", "hold_expires_at": NOW + 30_000}, NOW))

    def test_expired_hold(self):
        self.assertTrue(hold.is_free({"status": "held", "hold_expires_at": NOW - 1}, NOW))

    def test_hold_expiring_exactly_now(self):
        self.assertTrue(hold.is_free({"status": "held", "hold_expires_at": NOW}, NOW))

    def test_sold_with_old_expiry(self):
        self.assertFalse(hold.is_free({"status": "sold", "hold_expires_at": NOW - 60_000}, NOW))


class BestBlockTest(unittest.TestCase):
    def test_empty_theater_gets_the_middle_of_row_a(self):
        self.assertEqual(hold.best_block(empty_theater(), 2, 5, 10, NOW), ["A-5", "A-6"])

    def test_taken_seat_moves_the_block(self):
        seats = empty_theater()
        set_status(seats, "A-5", "sold")
        self.assertEqual(hold.best_block(seats, 2, 5, 10, NOW), ["A-6", "A-7"])

    def test_tie_goes_to_the_left(self):
        seats = empty_theater()
        set_status(seats, "A-5", "sold")
        set_status(seats, "A-6", "sold")
        # A-3 + A-4 and A-7 + A-8 both score 2.0
        self.assertEqual(hold.best_block(seats, 2, 5, 10, NOW), ["A-3", "A-4"])

    def test_middle_of_row_b_beats_edge_of_row_a(self):
        seats = empty_theater()
        for seat_num in range(4, 8):
            set_status(seats, f"A-{seat_num}", "sold")
        # row A's best is 5.25, row B's is 4.25
        self.assertEqual(hold.best_block(seats, 3, 5, 10, NOW), ["B-4", "B-5", "B-6"])

    def test_expired_hold_counts_as_free(self):
        seats = empty_theater()
        set_status(seats, "A-5", "held", NOW - 1)
        self.assertEqual(hold.best_block(seats, 2, 5, 10, NOW), ["A-5", "A-6"])

    def test_no_block_left(self):
        seats = empty_theater()
        for seat in seats:
            if seat["seat_num"] % 2 == 0:
                seat["status"] = "sold"
        self.assertEqual(hold.best_block(seats, 2, 5, 10, NOW), [])

    def test_other_sizes(self):
        seats = []
        for row_index in range(3):
            for seat_num in range(1, 13):
                seats.append({
                    "seat_id": f"{chr(ord('A') + row_index)}-{seat_num}",
                    "row_index": row_index,
                    "seat_num": seat_num,
                    "status": "available",
                })
        # 12 seats per row: the middle is 6.5
        self.assertEqual(hold.best_block(seats, 2, 3, 12, NOW), ["A-6", "A-7"])


if __name__ == "__main__":
    unittest.main()
