import json
import os
import boto3
import datatier
import tickets

sqs = boto3.client("sqs")

def lambda_handler(event, context):
    try:
        event_id = event["pathParameters"]["event_id"]
        hold_id = event["pathParameters"]["hold_id"]
        if event["body"] is None:
            return {"statusCode": 400, "body": json.dumps({"message": "missing request body"})}
        body = json.loads(event["body"])
        buyer_id = body.get("buyer_id")
        order_id = body.get("order_id")
        email = body.get("email")
        if email == "":
            email = None

        if not buyer_id or not order_id:
            return {"statusCode": 400, "body": json.dumps({"message": "missing buyer_id or order_id"})}

        seat_ids = []
        for seat in datatier.get_seats(event_id):
            if seat["hold_id"] == hold_id and seat["held_by"] == buyer_id:
                seat_ids.append(seat["seat_id"])

        if len(seat_ids) == 0:
            return {"statusCode": 400, "body": json.dumps({"message": "hold not found"})}

        codes = {}
        for seat_id in seat_ids:
            codes[seat_id] = tickets.make_code(os.environ["TICKET_SECRET"], event_id, seat_id, order_id)

        if datatier.create_order(order_id, event_id, hold_id, buyer_id, email, codes):
            sqs.send_message(
                QueueUrl=os.environ["CHECKOUT_QUEUE_URL"],
                MessageBody=json.dumps({"order_id": order_id}),
            )
        return {"statusCode": 200, "body": json.dumps({"message": "success", "order_id": order_id})}

    except Exception as err:
        print("ERROR:", str(err))
        return {"statusCode": 500, "body": json.dumps({"message": str(err)})}
