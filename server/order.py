import json

import datatier

def lambda_handler(event, context):
    try:
        order_id = event["pathParameters"]["order_id"]

        order = datatier.get_order(order_id)
        if order is None:
            return {"statusCode": 400, "body": json.dumps({"message": "order not found"})}

        tickets = {}
        if order["order_status"] == "confirmed":
            tickets = order["codes"]

        body = {
            "message": "success",
            "order_id": order_id,
            "order_status": order["order_status"],
            "tickets": tickets,
        }
        return {"statusCode": 200, "body": json.dumps(body)}

    except Exception as err:
        print("ERROR:", str(err))
        return {"statusCode": 500, "body": json.dumps({"message": str(err)})}
