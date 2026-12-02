import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))

import datatier

event_id = "avengers-doomsday"
name = "Avengers: Doomsday"
mode = "correct"

# starting over: clear out anything left from last time
for order in datatier.get_event_orders(event_id):
    datatier.orders_table.delete_item(Key={"order_id": order["order_id"]})

with datatier.seats_table.batch_writer() as batch:
    for seat in datatier.get_seats(event_id):
        batch.delete_item(Key={"event_id": event_id, "seat_id": seat["seat_id"]})

datatier.events_table.put_item(Item={
    "event_id": event_id,
    "name": name,
    "mode": mode,
    "num_rows": 5,
    "seats_per_row": 10,
    "conflicts": 0,
})

with datatier.seats_table.batch_writer() as batch:
    for row_index, row_letter in enumerate("ABCDE"):
        for seat_num in range(1, 11):
            batch.put_item(Item={
                "event_id": event_id,
                "seat_id": f"{row_letter}-{seat_num}",
                "row_index": row_index,
                "seat_num": seat_num,
                "status": "available",
            })

print(f"Added {event_id} ({mode}) with 50 seats")
