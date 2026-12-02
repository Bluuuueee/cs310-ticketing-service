import logging
import os
from configparser import ConfigParser

import requests

configur = ConfigParser()
configur.read(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ticketing-client-config.ini"))
WEB_SERVICE_URL = configur.get("client", "webservice")

def check_response(response):
  if response.status_code == 200:
    return response.json()
  elif response.status_code == 400:
    raise ValueError(response.json()["message"])
  elif response.status_code == 500:
    raise Exception(f"server failed: {response.json()['message']}")
  else:
    raise Exception(f"unexpected status {response.status_code}")

def get_seats(event_id):
  try:
    response = requests.get(WEB_SERVICE_URL + "/events/" + event_id + "/seats")
    body = check_response(response)

    seats = []
    for seat in body["seats"]:
      seats.append((seat["seat_id"], seat["row_index"], seat["status"]))

    return (body["name"], body["mode"], seats)

  except Exception as err:
    logging.error("get_seats():")
    logging.error(str(err))
    raise

def get_stats(event_id):
  try:
    response = requests.get(WEB_SERVICE_URL + "/events/" + event_id + "/stats")
    body = check_response(response)

    seats = body["seats"]
    orders = body["orders"]
    seat_counts = (seats["available"], seats["held"], seats["sold"])
    order_counts = (orders["pending"], orders["confirmed"], orders["failed"])

    return (body["mode"], seat_counts, order_counts, body["double_booked"], body["conflicts"])

  except Exception as err:
    logging.error("get_stats():")
    logging.error(str(err))
    raise

def post_hold(event_id, buyer_id, party_size):
  try:
    data = {"buyer_id": buyer_id, "party_size": party_size}
    response = requests.post(WEB_SERVICE_URL + "/events/" + event_id + "/holds", json=data)
    body = check_response(response)

    return (body["hold_id"], body["seats"], body["expires_at"])

  except Exception as err:
    logging.error("post_hold():")
    logging.error(str(err))
    raise

def post_checkout(event_id, hold_id, buyer_id, order_id, email = None):
  try:
    data = {"buyer_id": buyer_id, "order_id": order_id, "email": email}
    response = requests.post(WEB_SERVICE_URL + "/events/" + event_id + "/holds/" + hold_id + "/checkout", json=data)
    body = check_response(response)

    return body["order_id"]

  except Exception as err:
    logging.error("post_checkout():")
    logging.error(str(err))
    raise

def get_order(order_id):
  try:
    response = requests.get(WEB_SERVICE_URL + "/orders/" + order_id)
    body = check_response(response)

    tickets = []
    for seat_id in sorted(body["tickets"]):
      tickets.append((seat_id, body["tickets"][seat_id]))

    return (body["order_status"], tickets)

  except Exception as err:
    logging.error("get_order():")
    logging.error(str(err))
    raise

def post_scan(code, gate):
  try:
    response = requests.post(WEB_SERVICE_URL + "/tickets/scan", json={"code": code, "gate": gate})
    body = check_response(response)

    return (body["result"], body.get("seat_id"), body.get("first_gate"), body.get("first_used_at"))

  except Exception as err:
    logging.error("post_scan():")
    logging.error(str(err))
    raise