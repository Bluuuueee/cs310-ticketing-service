#
# Unit tests for ticketing API functions, run against the live web
# service. Run client/seed.py first: the tests expect a fresh
# avengers-doomsday event (5 rows of 10, correct mode).
#
# Modeled on the PhotoApp tests (Prof. Joe Hummel, Northwestern
# University).
#

import ticketing
import unittest
import sys
import logging
import uuid


EVENT_ID = "avengers-doomsday"


############################################################
#
# Unit tests
#
class TicketingTests(unittest.TestCase):
    #
    # NOTE: a unit test must start with "test" in order to be
    # discovered by Python's unit testing framework. Tests run
    # in name order, so test_01 initializes for the rest.
    #

  def test_01(self):
    print()
    print("** test_01: initialize **")

    success = ticketing.initialize('ticketing-client-config.ini')
    self.assertEqual(success, True)

    print("test passed!")

  def test_02(self):
    print()
    print("** test_02: get_seats **")

    (name, mode, seats) = ticketing.get_seats(EVENT_ID)

    self.assertEqual(name, "Avengers: Doomsday")
    self.assertEqual(mode, "correct")
    self.assertEqual(len(seats), 50)
    self.assertEqual(seats[0][0], "A-1")

    print("test passed!")

  def test_03(self):
    print()
    print("** test_03: get_seats, no such event **")

    with self.assertRaises(ValueError):
      ticketing.get_seats("no-such-event")

    print("test passed!")

  def test_04(self):
    print()
    print("** test_04: post_hold **")

    (hold_id, seat_ids, expires_at) = ticketing.post_hold(EVENT_ID, "test-buyer", 2)

    self.assertEqual(len(seat_ids), 2)
    self.assertGreater(expires_at, 0)

    print("test passed!")

  def test_05(self):
    print()
    print("** test_05: post_hold, bad party size **")

    with self.assertRaises(ValueError):
      ticketing.post_hold(EVENT_ID, "test-buyer", 9)

    print("test passed!")

  def test_06(self):
    print()
    print("** test_06: post_checkout, no such hold **")

    with self.assertRaises(ValueError):
      ticketing.post_checkout(EVENT_ID, "no-such-hold", "test-buyer", uuid.uuid4().hex)

    print("test passed!")

  def test_07(self):
    print()
    print("** test_07: get_order, no such order **")

    with self.assertRaises(ValueError):
      ticketing.get_order("no-such-order")

    print("test passed!")

  def test_08(self):
    print()
    print("** test_08: post_scan, fake ticket **")

    (result, seat_id, first_gate, first_used_at) = ticketing.post_scan("not-a-real-code", "north")

    self.assertEqual(result, "INVALID")
    self.assertEqual(seat_id, None)

    print("test passed!")

  def test_09(self):
    print()
    print("** test_09: get_stats **")

    (mode, seats, orders, double_booked, conflicts) = ticketing.get_stats(EVENT_ID)

    self.assertEqual(mode, "correct")
    self.assertEqual(sum(seats), 50)
    self.assertEqual(double_booked, [])

    print("test passed!")


############################################################
#
# main
#

#
# eliminate traceback so we just get error message:
#
sys.tracebacklimit = 0

#
# capture logging output in file 'log.txt'
#
logging.basicConfig(
  filename='log.txt',
  level=logging.INFO,
  format='%(asctime)s - %(levelname)s - %(message)s',
  filemode='w'
)

if __name__ == '__main__':
  unittest.main()
