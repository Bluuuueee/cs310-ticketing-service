import hashlib
import hmac


# a ticket code is event_id|seat_id|order_id|signature. The signature is
# an HMAC made with a secret only the server knows, so nobody else can
# make a ticket, and changing any part of one breaks the signature
def signature(secret, message):
    return hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest()


def make_code(secret, event_id, seat_id, order_id):
    message = f"{event_id}|{seat_id}|{order_id}"
    return message + "|" + signature(secret, message)


def is_genuine(secret, code):
    parts = code.split("|")
    if len(parts) != 4:
        return False

    event_id, seat_id, order_id, supplied = parts
    expected = signature(secret, f"{event_id}|{seat_id}|{order_id}")

    # compare_digest so the timing doesn't give away the signature
    return hmac.compare_digest(supplied.encode(), expected.encode())
