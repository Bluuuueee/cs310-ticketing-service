import hashlib
import hmac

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

    return hmac.compare_digest(supplied.encode(), expected.encode())
