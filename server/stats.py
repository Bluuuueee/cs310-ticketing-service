import json
import time

import datatier
import hold


def lambda_handler(event, context):
    try:
        event_id = event["pathParameters"]["event_id"]

        concert = datatier.get_event(event_id)

        if concert is None:
            return {"statusCode": 400, "body": json.dumps({"message": "event not found"})}

        now = int(time.time() * 1000)
        seats = {"available": 0, "held": 0, "sold": 0}

        for seat in datatier.get_seats(event_id):
            if hold.is_free(seat, now):
                seats["available"] += 1
            else:
                seats[seat["status"]] += 1

        orders = {"pending": 0, "confirmed": 0, "failed": 0}
        for row in datatier.get_order_counts(event_id):
            orders[row["order_status"]] = row["count"]

        body = {
            "message": "success",
            "mode": concert["mode"],
            "seats": seats,
            "orders": orders,
            "double_booked": datatier.get_double_booked(event_id),
            "conflicts": concert["conflicts"],
        }

        return {"statusCode": 200, "body": json.dumps(body)}

    except Exception as err:
        print("ERROR:", str(err))
        return {"statusCode": 500, "body": json.dumps({"message": str(err)})}
