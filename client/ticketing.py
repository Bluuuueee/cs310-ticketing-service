#
# Ticketing API functions that interact with the ticketing web
# service to hold seats, check out, look up orders, scan tickets,
# and view an event's seats and stats.
#
# Modeled on the PhotoApp client API (Prof. Joe Hummel,
# Northwestern University).
#

import logging
import requests
from requests.exceptions import HTTPError, ConnectionError, Timeout
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from configparser import ConfigParser


#
# module-level variables:
#
WEB_SERVICE_URL = 'set via call to initialize()'


###################################################################
#
# initialize
#
# Initializes local environment needed to access the ticketing web
# service, based on given client-side configuration file. Call
# this function only once, and call before calling any other
# API functions.
#
# NOTE: does not check to make sure we can actually reach the
# web service. Call get_seats() or get_stats() to check.
#
def initialize(client_config_file):
  """
  Initializes local environment, returning True if successful and
  raising an exception if not. Call this function only once, and
  call before calling any other API functions.

  Parameters
  ----------
  client_config_file is the name of the client-side configuration
  file, probably 'ticketing-client-config.ini', which contains URL
  for web service.

  Returns
  -------
  True if successful, raises an exception if not
  """

  try:
    #
    # extract and save URL of web service for other API functions:
    #
    global WEB_SERVICE_URL

    configur = ConfigParser()
    configur.read(client_config_file)
    WEB_SERVICE_URL = configur.get('client', 'webservice')

    #
    # success:
    #
    return True

  except Exception as err:
    logging.error("initialize():")
    logging.error(str(err))
    raise


###################################################################
#
# check_response
#
# Every API function handles errors the same way, so the shared
# part lives here. On 400 the web service sends back a message
# saying what was wrong with the request, so we raise ValueError;
# on 500 the server side failed, so we raise HTTPError; anything
# else is unexpected and has no JSON body, so we let requests
# raise the proper HTTPError for us.
#
# NOTE: none of these exceptions trigger the retry mechanism,
# since we reached the server; only ConnectionError and Timeout
# are retried.
#
def check_response(response):
  if response.status_code == 200:
    return response.json()
  elif response.status_code == 400:
    body = response.json()
    msg = body['message']
    raise ValueError(msg)
  elif response.status_code == 500:
    body = response.json()
    msg = body['message']
    err_msg = f"status code {response.status_code}: {msg}"
    raise HTTPError(err_msg)
  else:
    response.raise_for_status()
    #
    # some other 2xx/3xx we don't expect:
    #
    raise HTTPError(f"unexpected status code {response.status_code}")


###################################################################
#
# get_seats
#
@retry(stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type((ConnectionError, Timeout)),
        reraise=True
      )
def get_seats(event_id):
  """
  Returns the event's name, mode, and seats as a tuple (name, mode,
  seats). mode is 'correct' or 'naive'. seats is a list of tuples
  (seat_id, row_index, status), in order row by row, where status
  is 'available', 'held', or 'sold'. An invalid event_id is
  considered a ValueError, "no such event". Exceptions of type
  HTTPError are from the underlying web service.

  Parameters
  ----------
  event_id of the event

  Returns
  -------
  the tuple (name, mode, seats), raises an exception on error
  """

  try:
    baseurl = WEB_SERVICE_URL

    url = baseurl + "/events/" + event_id + "/seats"

    response = requests.get(url)

    body = check_response(response)

    #
    # rows is a dictionary-like list of objects, so
    # let's extract the values and discard the keys
    # to honor the API's return value:
    #
    seats = []

    for row in body['seats']:
      seat_id = row["seat_id"]
      row_index = row["row_index"]
      status = row["status"]
      #
      seat = (seat_id, row_index, status)
      seats.append(seat)

    return (body['name'], body['mode'], seats)

  except Exception as err:
    logging.error("get_seats():")
    logging.error(str(err))
    #
    # raise exception to trigger retry mechanism if appropriate:
    #
    raise

  finally:
    # nothing to do
    pass


###################################################################
#
# get_stats
#
@retry(stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type((ConnectionError, Timeout)),
        reraise=True
      )
def get_stats(event_id):
  """
  Returns the event's stats as a tuple (mode, seats, orders,
  double_booked, conflicts), where seats is the tuple (available,
  held, sold), orders is the tuple (pending, confirmed, failed),
  double_booked is a list of seat_ids sold more than once, and
  conflicts is the number of times a hold lost a race for its
  seats. An invalid event_id is considered a ValueError, "no such
  event". Exceptions of type HTTPError are from the underlying web
  service.

  Parameters
  ----------
  event_id of the event

  Returns
  -------
  the tuple (mode, seats, orders, double_booked, conflicts), raises
  an exception on error
  """

  try:
    baseurl = WEB_SERVICE_URL

    url = baseurl + "/events/" + event_id + "/stats"

    response = requests.get(url)

    body = check_response(response)

    seat_counts = body['seats']
    seats = (seat_counts['available'], seat_counts['held'], seat_counts['sold'])

    order_counts = body['orders']
    orders = (order_counts['pending'], order_counts['confirmed'], order_counts['failed'])

    return (body['mode'], seats, orders, body['double_booked'], body['conflicts'])

  except Exception as err:
    logging.error("get_stats():")
    logging.error(str(err))
    #
    # raise exception to trigger retry mechanism if appropriate:
    #
    raise

  finally:
    # nothing to do
    pass


###################################################################
#
# post_hold
#
@retry(stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type((ConnectionError, Timeout)),
        reraise=True
      )
def post_hold(event_id, buyer_id, party_size):
  """
  Holds the best block of party_size seats side by side for this
  buyer for 30 seconds. Returns the tuple (hold_id, seat_ids,
  expires_at), where expires_at is in milliseconds since the epoch.
  A bad request is considered a ValueError, e.g. "no such event",
  "no seats available together", or "reservation failed, try
  again". Exceptions of type HTTPError are from the underlying web
  service.

  Parameters
  ----------
  event_id of the event
  buyer_id of the buyer
  party_size, from 1 to 4

  Returns
  -------
  the tuple (hold_id, seat_ids, expires_at), raises an exception
  on error
  """

  try:
    data = {"buyer_id": buyer_id, "party_size": party_size}

    baseurl = WEB_SERVICE_URL
    url = baseurl + "/events/" + event_id + "/holds"

    response = requests.post(url, json=data)  # post data in body of request

    body = check_response(response)

    return (body['hold_id'], body['seats'], body['expires_at'])

  except Exception as err:
    logging.error("post_hold():")
    logging.error(str(err))
    #
    # raise exception to trigger retry mechanism if appropriate:
    #
    raise

  finally:
    # nothing to do
    pass


###################################################################
#
# post_checkout
#
@retry(stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type((ConnectionError, Timeout)),
        reraise=True
      )
def post_checkout(event_id, hold_id, buyer_id, order_id, email = None):
  """
  Checks out a hold: the order is saved as pending and a worker
  confirms it in the background, so call get_order() to see when
  it's done. The caller picks the order_id (e.g. uuid.uuid4().hex)
  so that sending the same checkout twice, e.g. on a retry, makes
  only one order. If an email is given, the tickets are emailed
  there once the order is confirmed. An invalid hold is considered
  a ValueError, "no such hold". Exceptions of type HTTPError are
  from the underlying web service.

  Parameters
  ----------
  event_id of the event
  hold_id returned by post_hold()
  buyer_id of the buyer who made the hold
  order_id for the new order, chosen by the caller
  email (optional) to send the tickets to

  Returns
  -------
  the order_id, raises an exception on error
  """

  try:
    data = {"buyer_id": buyer_id, "order_id": order_id, "email": email}

    baseurl = WEB_SERVICE_URL
    url = baseurl + "/events/" + event_id + "/holds/" + hold_id + "/checkout"

    response = requests.post(url, json=data)  # post data in body of request

    body = check_response(response)

    return body['order_id']

  except Exception as err:
    logging.error("post_checkout():")
    logging.error(str(err))
    #
    # raise exception to trigger retry mechanism if appropriate:
    #
    raise

  finally:
    # nothing to do
    pass


###################################################################
#
# get_order
#
@retry(stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type((ConnectionError, Timeout)),
        reraise=True
      )
def get_order(order_id):
  """
  Returns the order's status and tickets as a tuple (order_status,
  tickets). order_status is 'pending', 'confirmed', or 'failed'.
  tickets is a list of tuples (seat_id, ticket_code) ordered by
  seat_id, and is empty unless the order is confirmed. An invalid
  order_id is considered a ValueError, "no such order". Exceptions
  of type HTTPError are from the underlying web service.

  Parameters
  ----------
  order_id of the order

  Returns
  -------
  the tuple (order_status, tickets), raises an exception on error
  """

  try:
    baseurl = WEB_SERVICE_URL

    url = baseurl + "/orders/" + order_id

    response = requests.get(url)

    body = check_response(response)

    tickets = []

    for seat_id in sorted(body['tickets']):
      ticket_code = body['tickets'][seat_id]
      #
      ticket = (seat_id, ticket_code)
      tickets.append(ticket)

    return (body['order_status'], tickets)

  except Exception as err:
    logging.error("get_order():")
    logging.error(str(err))
    #
    # raise exception to trigger retry mechanism if appropriate:
    #
    raise

  finally:
    # nothing to do
    pass


###################################################################
#
# post_scan
#
@retry(stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type((ConnectionError, Timeout)),
        reraise=True
      )
def post_scan(code, gate):
  """
  Scans a ticket at a gate. Returns the tuple (result, seat_id,
  first_gate, first_used_at). result is 'ADMIT' the first time a
  genuine ticket is scanned, 'ALREADY_USED' after that, and
  'INVALID' for a fake or unconfirmed ticket. seat_id is None for
  INVALID; first_gate and first_used_at are set only for
  ALREADY_USED, and are None otherwise. Exceptions of type
  HTTPError are from the underlying web service.

  Parameters
  ----------
  code is the ticket code from get_order()
  gate is the name of the gate doing the scan, e.g. 'north'

  Returns
  -------
  the tuple (result, seat_id, first_gate, first_used_at), raises
  an exception on error
  """

  try:
    data = {"code": code, "gate": gate}

    baseurl = WEB_SERVICE_URL
    url = baseurl + "/tickets/scan"

    response = requests.post(url, json=data)  # post data in body of request

    body = check_response(response)

    return (body['result'], body.get('seat_id'), body.get('first_gate'), body.get('first_used_at'))

  except Exception as err:
    logging.error("post_scan():")
    logging.error(str(err))
    #
    # raise exception to trigger retry mechanism if appropriate:
    #
    raise

  finally:
    # nothing to do
    pass
