import os
import sys
import unittest
import unittest.mock

os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-2")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))

import worker

PENDING_ORDER = {
    "order_id": "order-1",
    "event_id": "concert-1",
    "hold_id": "hold-1",
    "seats": ["A-5", "A-6"],
    "order_status": "pending",
    "email": None,
}
SQS_EVENT = {"Records": [{"body": '{"order_id": "order-1"}'}]}


# datatier and the payment are swapped for fakes, so no AWS is needed
@unittest.mock.patch("worker.simulate_payment")
@unittest.mock.patch("worker.send_receipt")
@unittest.mock.patch("worker.datatier")
class WorkerTest(unittest.TestCase):

    def test_confirms_a_pending_order(self, datatier, send_receipt, payment):
        datatier.get_order.return_value = PENDING_ORDER
        datatier.get_event.return_value = {"mode": "correct"}
        datatier.confirm_order.return_value = True

        worker.lambda_handler(SQS_EVENT, None)

        order, now, naive = datatier.confirm_order.call_args[0]
        self.assertEqual(order["order_id"], "order-1")
        self.assertFalse(naive)
        datatier.fail_order.assert_not_called()

    def test_duplicate_delivery_does_nothing(self, datatier, send_receipt, payment):
        datatier.get_order.return_value = dict(PENDING_ORDER, order_status="confirmed")

        worker.lambda_handler(SQS_EVENT, None)

        payment.assert_not_called()
        datatier.confirm_order.assert_not_called()

    def test_expired_hold_fails_the_order(self, datatier, send_receipt, payment):
        datatier.get_order.return_value = PENDING_ORDER
        datatier.get_event.return_value = {"mode": "correct"}
        datatier.confirm_order.return_value = False

        worker.lambda_handler(SQS_EVENT, None)

        datatier.fail_order.assert_called_once_with("order-1")

    def test_payment_failure_raises_so_sqs_retries(self, datatier, send_receipt, payment):
        datatier.get_order.return_value = PENDING_ORDER
        datatier.get_event.return_value = {"mode": "correct"}
        payment.side_effect = Exception("payment failed")

        with self.assertRaises(Exception):
            worker.lambda_handler(SQS_EVENT, None)
        datatier.confirm_order.assert_not_called()

    def test_naive_mode_is_passed_through(self, datatier, send_receipt, payment):
        datatier.get_order.return_value = PENDING_ORDER
        datatier.get_event.return_value = {"mode": "naive"}
        datatier.confirm_order.return_value = True

        worker.lambda_handler(SQS_EVENT, None)

        self.assertTrue(datatier.confirm_order.call_args[0][2])

    def test_receipt_only_when_confirmed_with_an_email(self, datatier, send_receipt, payment):
        datatier.get_event.return_value = {"mode": "correct"}

        datatier.get_order.return_value = PENDING_ORDER
        datatier.confirm_order.return_value = True
        worker.lambda_handler(SQS_EVENT, None)
        send_receipt.assert_not_called()

        datatier.get_order.return_value = dict(PENDING_ORDER, email="me@example.com")
        datatier.confirm_order.return_value = False
        worker.lambda_handler(SQS_EVENT, None)
        send_receipt.assert_not_called()

        datatier.confirm_order.return_value = True
        worker.lambda_handler(SQS_EVENT, None)
        send_receipt.assert_called_once()


if __name__ == "__main__":
    unittest.main()
