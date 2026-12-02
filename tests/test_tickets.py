import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))

import tickets

SECRET = "test-secret"


class TicketTest(unittest.TestCase):

    def test_genuine_ticket(self):
        code = tickets.make_code(SECRET, "concert-1", "A-5", "order-1")
        self.assertTrue(code.startswith("concert-1|A-5|order-1|"))
        self.assertTrue(tickets.is_genuine(SECRET, code))

    def test_edited_seat(self):
        code = tickets.make_code(SECRET, "concert-1", "A-5", "order-1")
        self.assertFalse(tickets.is_genuine(SECRET, code.replace("A-5", "A-6")))

    def test_edited_signature(self):
        code = tickets.make_code(SECRET, "concert-1", "A-5", "order-1")
        last = "0" if code[-1] != "0" else "1"
        self.assertFalse(tickets.is_genuine(SECRET, code[:-1] + last))

    def test_wrong_secret(self):
        code = tickets.make_code(SECRET, "concert-1", "A-5", "order-1")
        self.assertFalse(tickets.is_genuine("some-other-secret", code))

    def test_not_a_ticket(self):
        self.assertFalse(tickets.is_genuine(SECRET, "hello"))
        self.assertFalse(tickets.is_genuine(SECRET, "a|b|c|d|e"))
        self.assertFalse(tickets.is_genuine(SECRET, "a|b|c|é"))


if __name__ == "__main__":
    unittest.main()
