import boto3

dynamodb = boto3.resource("dynamodb")
events_table = dynamodb.Table("ticketing-events")
seats_table = dynamodb.Table("ticketing-seats")
orders_table = dynamodb.Table("ticketing-orders")
client = dynamodb.meta.client

def get_event(event_id):
    response = events_table.get_item(Key={"event_id": event_id}, ConsistentRead=True)
    event = response.get("Item")

    if event is None:
        return None

    event["num_rows"] = int(event["num_rows"])
    event["seats_per_row"] = int(event["seats_per_row"])
    event["conflicts"] = int(event["conflicts"])
    return event

def get_seats(event_id):
    response = seats_table.query(
        KeyConditionExpression="event_id = :e",
        ExpressionAttributeValues={":e": event_id},
        ConsistentRead=True,
    )

    seats = []
    for seat in response["Items"]:
        seat["row_index"] = int(seat["row_index"])
        seat["seat_num"] = int(seat["seat_num"])
        seat["hold_id"] = seat.get("hold_id")
        seat["held_by"] = seat.get("held_by")
        seats.append(seat)

    seats.sort(key=lambda seat: (seat["row_index"], seat["seat_num"]))
    return seats

def add_conflict(event_id):
    events_table.update_item(
        Key={"event_id": event_id},
        UpdateExpression="SET conflicts = conflicts + :one",
        ExpressionAttributeValues={":one": 1},
    )

def reserve_seats(event_id, seat_ids, buyer_id, hold_id, now, expires_at):
    writes = []
    for seat_id in seat_ids:
        writes.append({
            "Update": {
                "TableName": "ticketing-seats",
                "Key": {"event_id": event_id, "seat_id": seat_id},
                "UpdateExpression": "SET #status = :held, held_by = :buyer, hold_id = :hold, hold_expires_at = :expires",
                "ConditionExpression": "#status = :available OR (#status = :held AND hold_expires_at <= :now)",
                "ExpressionAttributeNames": {"#status": "status"},
                "ExpressionAttributeValues": {
                    ":held": "held",
                    ":available": "available",
                    ":buyer": buyer_id,
                    ":hold": hold_id,
                    ":expires": expires_at,
                    ":now": now,
                },
            }
        })

    try:
        client.transact_write_items(TransactItems=writes)
        return True
    except client.exceptions.TransactionCanceledException:
        return False

def reserve_seats_naive(event_id, seat_ids, buyer_id, hold_id, expires_at):
    for seat_id in seat_ids:
        seats_table.update_item(
            Key={"event_id": event_id, "seat_id": seat_id},
            UpdateExpression="SET #status = :held, held_by = :buyer, hold_id = :hold, hold_expires_at = :expires",
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={
                ":held": "held",
                ":buyer": buyer_id,
                ":hold": hold_id,
                ":expires": expires_at,
            },
        )

def create_order(order_id, event_id, hold_id, buyer_id, email, codes):
    order = {
        "order_id": order_id,
        "event_id": event_id,
        "hold_id": hold_id,
        "buyer_id": buyer_id,
        "email": email,
        "codes": codes,
        "order_status": "pending",
    }
    try:
        orders_table.put_item(Item=order, ConditionExpression="attribute_not_exists(order_id)")
        return True
    except client.exceptions.ConditionalCheckFailedException:
        return False

def get_order(order_id):
    response = orders_table.get_item(Key={"order_id": order_id}, ConsistentRead=True)
    return response.get("Item")

def confirm_order(order, now, naive):
    writes = []
    for seat_id in order["codes"]:
        if naive:
            writes.append({
                "Update": {
                    "TableName": "ticketing-seats",
                    "Key": {"event_id": order["event_id"], "seat_id": seat_id},
                    "UpdateExpression": "SET #status = :sold, sold_to = :order",
                    "ExpressionAttributeNames": {"#status": "status"},
                    "ExpressionAttributeValues": {":sold": "sold", ":order": order["order_id"]},
                }
            })
        else:
            writes.append({
                "Update": {
                    "TableName": "ticketing-seats",
                    "Key": {"event_id": order["event_id"], "seat_id": seat_id},
                    "UpdateExpression": "SET #status = :sold, sold_to = :order",
                    "ConditionExpression": "#status = :held AND hold_id = :hold AND hold_expires_at > :now",
                    "ExpressionAttributeNames": {"#status": "status"},
                    "ExpressionAttributeValues": {
                        ":sold": "sold",
                        ":order": order["order_id"],
                        ":held": "held",
                        ":hold": order["hold_id"],
                        ":now": now,
                    },
                }
            })

    writes.append({
        "Update": {
            "TableName": "ticketing-orders",
            "Key": {"order_id": order["order_id"]},
            "UpdateExpression": "SET order_status = :confirmed",
            "ConditionExpression": "order_status = :pending",
            "ExpressionAttributeValues": {":confirmed": "confirmed", ":pending": "pending"},
        }
    })

    try:
        client.transact_write_items(TransactItems=writes)
        return True
    except client.exceptions.TransactionCanceledException:
        return False

def fail_order(order_id):
    orders_table.update_item(
        Key={"order_id": order_id},
        UpdateExpression="SET order_status = :failed",
        ConditionExpression="order_status = :pending",
        ExpressionAttributeValues={":failed": "failed", ":pending": "pending"},
    )

def get_event_orders(event_id):
    response = orders_table.scan(ConsistentRead=True)
    orders = []
    for order in response["Items"]:
        if order["event_id"] == event_id:
            orders.append(order)
    return orders


def get_order_counts(event_id):
    counts = {"pending": 0, "confirmed": 0, "failed": 0}
    for order in get_event_orders(event_id):
        counts[order["order_status"]] += 1

    rows = []
    for order_status in counts:
        rows.append({"order_status": order_status, "count": counts[order_status]})
    return rows


def get_double_booked(event_id):
    sold = []
    double_booked = []
    for order in get_event_orders(event_id):
        if order["order_status"] == "confirmed":
            for seat_id in order["codes"]:
                if seat_id in sold and seat_id not in double_booked:
                    double_booked.append(seat_id)
                sold.append(seat_id)
    return double_booked

def get_seat(event_id, seat_id):
    response = seats_table.get_item(Key={"event_id": event_id, "seat_id": seat_id}, ConsistentRead=True)
    seat = response.get("Item")
    if seat is not None and "used_at" in seat:
        seat["used_at"] = int(seat["used_at"])
    return seat

def use_seat(event_id, seat_id, order_id, gate, now):
    try:
        seats_table.update_item(
            Key={"event_id": event_id, "seat_id": seat_id},
            UpdateExpression="SET used_at = :now, used_gate = :gate",
            ConditionExpression="#status = :sold AND sold_to = :order AND attribute_not_exists(used_at)",
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={":sold": "sold", ":order": order_id, ":now": now, ":gate": gate},
        )
        return True
    except client.exceptions.ConditionalCheckFailedException:
        return False