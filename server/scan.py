import json
import os
import time

import datatier
import tickets


def lambda_handler(event, context):
    try:
        if event["body"] is None:
            return {"statusCode": 400, "body": json.dumps({"message": "missing request body"})}
        body = json.loads(event["body"])
        code = body.get("code", "")
        gate = body.get("gate", "")

        if not tickets.is_genuine(os.environ["TICKET_SECRET"], code):
            return {"statusCode": 200, "body": json.dumps({"message": "success", "result": "INVALID"})}

        event_id, seat_id, order_id, signature = code.split("|")

        if datatier.use_seat(event_id, seat_id, order_id, gate, int(time.time() * 1000)):
            body = {"message": "success", "result": "ADMIT", "seat_id": seat_id}
            return {"statusCode": 200, "body": json.dumps(body)}

        seat = datatier.get_seat(event_id, seat_id)
        if seat is None or seat.get("sold_to") != order_id or "used_at" not in seat:
            return {"statusCode": 200, "body": json.dumps({"message": "success", "result": "INVALID"})}

        body = {
            "message": "success",
            "result": "ALREADY_USED",
            "seat_id": seat_id,
            "first_gate": seat["used_gate"],
            "first_used_at": seat["used_at"],
        }
        return {"statusCode": 200, "body": json.dumps(body)}

    except Exception as err:
        print("ERROR:", str(err))
        return {"statusCode": 500, "body": json.dumps({"message": str(err)})}