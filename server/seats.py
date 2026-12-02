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
        seats = []
        for seat in datatier.get_seats(event_id):
            status = seat["status"]
            # clean up expired holds
            if hold.is_free(seat, now):
                status = "available"
            seats.append({"seat_id": seat["seat_id"], "row_index": seat["row_index"], "status": status})

        body = {
            "message": "success",
            "name": concert["name"],
            "mode": concert["mode"],
            "seats": seats,
        }

        return {"statusCode": 200, "body": json.dumps(body)}

    except Exception as err:
        print("ERROR:", str(err))
        return {"statusCode": 500, "body": json.dumps({"message": str(err)})}
