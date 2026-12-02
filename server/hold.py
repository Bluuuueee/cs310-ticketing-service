import json
import time
import uuid

import datatier


def is_free(seat, now):
    if seat["status"] == "available":
        return True
    return seat["status"] == "held" and seat["hold_expires_at"] <= now


def best_block(seats, party_size, rows, seats_per_row, now):
    free = []
    for seat in seats:
        if is_free(seat, now):
            free.append(seat["seat_id"])

    middle = (seats_per_row + 1) / 2
    best = []
    best_score = float("inf")

    for row_index in range(rows):
        row_letter = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[row_index]
        for first in range(1, seats_per_row - party_size + 2):
            block = []
            score = 0
            for seat_num in range(first, first + party_size):
                block.append(f"{row_letter}-{seat_num}")
                score += row_index + 0.5 * abs(seat_num - middle)

            all_free = True
            for seat_id in block:
                if seat_id not in free:
                    all_free = False

            if all_free and score < best_score:
                best = block
                best_score = score
    return best

def lambda_handler(event, context):
    try:
        event_id = event["pathParameters"]["event_id"]
        if event["body"] is None:
            return {"statusCode": 400, "body": json.dumps({"message": "missing request body"})}
        body = json.loads(event["body"])
        buyer_id = body.get("buyer_id")
        party_size = body.get("party_size")

        if not buyer_id:
            return {"statusCode": 400, "body": json.dumps({"message": "missing buyer_id"})}
        if party_size not in [1, 2, 3, 4]:
            return {"statusCode": 400, "body": json.dumps({"message": "party_size must be 1-4"})}

        concert = datatier.get_event(event_id)
        if concert is None:
            return {"statusCode": 400, "body": json.dumps({"message": "event not found"})}

        hold_id = str(uuid.uuid4())

        now = int(time.time() * 1000)
        seats = datatier.get_seats(event_id)
        seat_ids = best_block(seats, party_size, concert["num_rows"], concert["seats_per_row"], now)
        if len(seat_ids) == 0:
            return {"statusCode": 400, "body": json.dumps({"message": "no adjacent seats available"})}

        expires_at = now + 30 * 1000
        if concert["mode"] == "naive":
            datatier.reserve_seats_naive(event_id, seat_ids, buyer_id, hold_id, expires_at)
            reserved = True
        else:
            reserved = datatier.reserve_seats(event_id, seat_ids, buyer_id, hold_id, now, expires_at)

        if reserved:
            body = {"message": "success", "hold_id": hold_id, "seats": seat_ids, "expires_at": expires_at}
            return {"statusCode": 200, "body": json.dumps(body)}

        # unsuccessful
        datatier.add_conflict(event_id)
        return {"statusCode": 400, "body": json.dumps({"message": "seats taken, try again"})}

    except Exception as err:
        print("ERROR:", str(err))
        return {"statusCode": 500, "body": json.dumps({"message": str(err)})}
