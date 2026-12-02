#
# Simple client-side testing code for ticketing API functions.
# Walks through one purchase on the seeded avengers-doomsday
# event: seats, stats, hold, checkout, order, and two scans.
#
# For the race-condition demos, run demo.py instead.
#
# Modeled on the PhotoApp client (Prof. Joe Hummel, Northwestern
# University).
#

import ticketing
import logging
import sys
import time
import uuid


###################################################################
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

event_id = "avengers-doomsday"
buyer_id = "matt"

#
# run and test:
#
print()
print("**starting**")
print()

print("initializing:")
success = ticketing.initialize('ticketing-client-config.ini')
print(success)

if not success:
  print("**ERROR: ticketing failed to initialize, check log for errors")
  sys.exit(0)

print()

#
# get_seats:
#
try:
  print("**get_seats:")
  (name, mode, seats) = ticketing.get_seats(event_id)
  print(f"name: {name}")
  print(f"mode: {mode}")

  for seat in seats:
    print(seat)

except Exception as err:
  print("CLIENT ERROR:")
  print(str(err))

print()

#
# get_stats:
#
try:
  print("**get_stats:")
  (mode, seat_counts, order_counts, double_booked, conflicts) = ticketing.get_stats(event_id)
  print(f"seats (available, held, sold): {seat_counts}")
  print(f"orders (pending, confirmed, failed): {order_counts}")
  print(f"double_booked: {double_booked}")
  print(f"conflicts: {conflicts}")

except Exception as err:
  print("CLIENT ERROR:")
  print(str(err))

print()

#
# post_hold:
#
hold_id = None

try:
  print("**post_hold:")
  (hold_id, seat_ids, expires_at) = ticketing.post_hold(event_id, buyer_id, 2)
  print(f"hold_id: {hold_id}")
  print(f"seat_ids: {seat_ids}")
  print(f"expires_at: {expires_at}")

except Exception as err:
  print("CLIENT ERROR:")
  print(str(err))

print()

#
# post_checkout:
#
order_id = None

try:
  print("**post_checkout:")
  if hold_id is None:
    print("skipped, no hold")
  else:
    order_id = ticketing.post_checkout(event_id, hold_id, buyer_id, uuid.uuid4().hex)
    print(f"order_id: {order_id}")

except Exception as err:
  print("CLIENT ERROR:")
  print(str(err))

print()

#
# get_order: the worker confirms the order in the background,
# so check once a second until it's no longer pending:
#
tickets = []

try:
  print("**get_order:")
  if order_id is None:
    print("skipped, no order")
  else:
    for attempt in range(90):
      (order_status, tickets) = ticketing.get_order(order_id)
      if order_status != "pending":
        break
      time.sleep(1)

    print(f"order_status: {order_status}")

    for ticket in tickets:
      print(ticket)

except Exception as err:
  print("CLIENT ERROR:")
  print(str(err))

print()

#
# post_scan: the first scan should ADMIT, the second should
# come back ALREADY_USED:
#
try:
  print("**post_scan:")
  if len(tickets) == 0:
    print("skipped, no tickets")
  else:
    (seat_id, ticket_code) = tickets[0]
    print(ticketing.post_scan(ticket_code, "north"))
    print(ticketing.post_scan(ticket_code, "south"))

except Exception as err:
  print("CLIENT ERROR:")
  print(str(err))

#
# done:
#
print()
print("**done**")
print()
