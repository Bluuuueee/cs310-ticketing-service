#
# Command-line demos for the ticketing API functions in ticketing.py.
# Each run does one command, so several copies can run at once to
# show the race conditions (see the README):
#
#   python3 demo.py seats EVENT_ID
#   python3 demo.py stats EVENT_ID
#   python3 demo.py hold EVENT_ID BUYER_ID PARTY_SIZE
#   python3 demo.py checkout EVENT_ID HOLD_ID BUYER_ID [EMAIL]
#   python3 demo.py buy EVENT_ID BUYER_ID PARTY_SIZE [EMAIL]
#   python3 demo.py scan CODE GATE
#
# For the PhotoApp-style walkthrough, run client.py instead.
#

import ticketing
import logging
import sys
import time
import uuid


###################################################################
#
# seats
#
# Prints the seat map, one line per row:
#   . = available, h = held, X = sold
#
def seats(event_id):
  print("**get_seats:")
  (name, mode, seat_list) = ticketing.get_seats(event_id)

  print(f"{name} ({mode} mode)")

  symbols = {"available": ".", "held": "h", "sold": "X"}
  line = ""
  current_row = 0

  for (seat_id, row_index, status) in seat_list:
    if row_index != current_row:
      print(line)
      line = ""
      current_row = row_index
    line += symbols[status] + " "

  print(line)


###################################################################
#
# stats
#
def stats(event_id):
  print("**get_stats:")
  (mode, seat_counts, order_counts, double_booked, conflicts) = ticketing.get_stats(event_id)

  (available, held, sold) = seat_counts
  (pending, confirmed, failed) = order_counts

  print(f"mode: {mode}")
  print(f"seats: {available} available, {held} held, {sold} sold")
  print(f"orders: {pending} pending, {confirmed} confirmed, {failed} failed")
  print(f"double booked: {double_booked}")
  print(f"conflicts: {conflicts}")


###################################################################
#
# hold
#
# Returns the hold_id.
#
def hold(event_id, buyer_id, party_size):
  print("**post_hold:")
  (hold_id, seat_ids, expires_at) = ticketing.post_hold(event_id, buyer_id, party_size)

  print(f"hold_id: {hold_id}")
  print(f"seats: {seat_ids}")
  print(f"expires_at: {expires_at}")

  return hold_id


###################################################################
#
# checkout
#
# Checks out, then waits up to 90 seconds for the worker to
# confirm the order, and prints the tickets.
#
def checkout(event_id, hold_id, buyer_id, email = None):
  print("**post_checkout:")
  order_id = uuid.uuid4().hex
  order_id = ticketing.post_checkout(event_id, hold_id, buyer_id, order_id, email)

  print(f"order_id: {order_id}")

  print("**get_order:")
  for attempt in range(90):
    (order_status, tickets) = ticketing.get_order(order_id)
    if order_status != "pending":
      break
    time.sleep(1)

  print(f"order: {order_status}")

  for (seat_id, ticket_code) in tickets:
    print(f"  {seat_id} {ticket_code}")


###################################################################
#
# scan
#
def scan(code, gate):
  print("**post_scan:")
  (result, seat_id, first_gate, first_used_at) = ticketing.post_scan(code, gate)

  if result == "ALREADY_USED":
    print(f"{gate}: {result} {seat_id}, first scanned at {first_gate} ({first_used_at})")
  elif result == "ADMIT":
    print(f"{gate}: {result} {seat_id}")
  else:
    print(f"{gate}: {result}")


###################################################################
#
# usage
#
def usage():
  print("usage:")
  print("  python3 demo.py seats EVENT_ID")
  print("  python3 demo.py stats EVENT_ID")
  print("  python3 demo.py hold EVENT_ID BUYER_ID PARTY_SIZE")
  print("  python3 demo.py checkout EVENT_ID HOLD_ID BUYER_ID [EMAIL]")
  print("  python3 demo.py buy EVENT_ID BUYER_ID PARTY_SIZE [EMAIL]")
  print("  python3 demo.py scan CODE GATE")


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

#
# run:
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

command = sys.argv[1] if len(sys.argv) > 1 else ""
args = sys.argv[2:]

try:
  if command == "seats" and len(args) == 1:
    seats(args[0])
  elif command == "stats" and len(args) == 1:
    stats(args[0])
  elif command == "hold" and len(args) == 3:
    hold(args[0], args[1], int(args[2]))
  elif command == "checkout" and len(args) in [3, 4]:
    email = args[3] if len(args) == 4 else None
    checkout(args[0], args[1], args[2], email)
  elif command == "buy" and len(args) in [3, 4]:
    email = args[3] if len(args) == 4 else None
    hold_id = hold(args[0], args[1], int(args[2]))
    print()
    checkout(args[0], hold_id, args[1], email)
  elif command == "scan" and len(args) == 2:
    scan(args[0], args[1])
  else:
    usage()

except Exception as err:
  print("CLIENT ERROR:")
  print(str(err))

#
# done:
#
print()
print("**done**")
print()
