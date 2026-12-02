import json
import os
import random
import time
import boto3

import datatier

ses = boto3.client("sesv2")

def simulate_payment():
    time.sleep(random.uniform(1, 3))
    if random.random() < 0.1:
        raise Exception("payment failed")

def send_receipt(order):
    concert = datatier.get_event(order["event_id"])
    text = f"Your order for {concert['name']} is confirmed.\n\n"
    text += "Show one ticket code per person at the door:\n"
    for seat_id, code in order["codes"].items():
        text += f"  {seat_id}: {code}\n"

    try:
        ses.send_email(
            FromEmailAddress=os.environ["SES_FROM_EMAIL"],
            Destination={"ToAddresses": [order["email"]]},
            Content={
                "Simple": {
                    "Subject": {"Data": f"Your tickets for {concert['name']}"},
                    "Body": {"Text": {"Data": text}},
                }
            },
        )
    except Exception as err:
        print("Receipt failed:", str(err))

def lambda_handler(event, context):
    for record in event["Records"]:
        order_id = json.loads(record["body"])["order_id"]
        order = datatier.get_order(order_id)

        if order is None or order["order_status"] != "pending":
            continue

        concert = datatier.get_event(order["event_id"])
        naive = concert["mode"] == "naive"

        simulate_payment()

        now = int(time.time() * 1000)
        if datatier.confirm_order(order, now, naive):
            print("Confirmed order:", order_id)
            if order["email"]:
                send_receipt(order)
        else:
            print("Failing order:", order_id)
            datatier.fail_order(order_id)
