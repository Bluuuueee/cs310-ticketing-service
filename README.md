# Ticketing service (CS 310 final project)

A ticketing service on AWS. Three operations:

1. **Hold seats**: finds the best block of free seats side by side and claims them with one conditional `UPDATE` in a MySQL transaction. If someone else gets a seat first, the hold fails and the buyer can try again.
2. **Check out**: saves the order and puts it on an SQS queue. A worker Lambda fakes the payment, then marks the seats sold and the order confirmed in one transaction, and emails the tickets if the buyer gave an email.
3. **Scan a ticket**: checks the ticket's signature first (each code is signed with an HMAC, so fakes never reach the database), then marks it used with a conditional write, so two gates scanning the same ticket at once can't both let it in.

Every event is `correct` or `naive`. Naive mode skips the conditions and transactions, to show what goes wrong without them.

## Layout

```
create_db.sql      creates the database, tables, and user
server/            zipped and uploaded to every Lambda function
  hold.py          POST /events/{event_id}/holds
  seats.py         GET  /events/{event_id}/seats
  checkout.py      POST /events/{event_id}/holds/{hold_id}/checkout
  order.py         GET  /orders/{order_id}
  scan.py          POST /tickets/scan
  stats.py         GET  /events/{event_id}/stats
  web.py           GET  /   (serves web/index.html)
  worker.py        triggered by the SQS queue
  datatier.py      all the SQL
  tickets.py       signs and checks ticket codes
  web/index.html   the web page
client/
  ticketing.py                  client API: one function per endpoint
  client.py                     walks through one purchase using the API functions
  demo.py                       one command per run, for the race-condition demos
  tests.py                      tests the API functions against the live service
  ticketing-client-config.ini   URL of the web service
scripts/
  seed.py          creates an event and its seats, straight in DynamoDB
tests/             server unit tests, no AWS needed
```

## AWS setup (region us-east-2)

**RDS**: a MySQL instance that's publicly accessible, with a security group allowing port 3306. Change the password in `create_db.sql`, then run it:

```bash
mysql -h YOUR_ENDPOINT -u admin -p < create_db.sql
```

Then create `server/ticketing-config.ini` (it's in `.gitignore`, keep it out of git):

```
[rds]
endpoint = YOUR_ENDPOINT
port_number = 3306
user_name = ticketing-read-write
user_pwd = YOUR_PASSWORD
db_name = ticketing
```

**SQS**: `ticketing-checkout` with visibility timeout 15 s, and a dead-letter queue `ticketing-checkout-dlq` (max receives 3).

**IAM roles**:
- `ticketing-api-role`: AWSLambdaBasicExecutionRole, `sqs:SendMessage` on `ticketing-checkout`.
- `ticketing-worker-role`: AWSLambdaBasicExecutionRole, `sqs:ReceiveMessage`, `sqs:DeleteMessage`, `sqs:GetQueueAttributes` on `ticketing-checkout`, and `ses:SendEmail`.

**SES**: in SES > Verified identities, verify an email address. SES starts in sandbox mode, where it only sends to verified addresses, so use that same address for the sender and when you test receipts.

**Lambda functions** (Python 3.12). They all get the same zip (the server folder plus pymysql); the handler picks the file. Leave them out of a VPC so they can reach both RDS and SQS.

| Function | Handler | Role |
|---|---|---|
| `ticketing-hold` | `hold.lambda_handler` | api |
| `ticketing-seats` | `seats.lambda_handler` | api |
| `ticketing-checkout` | `checkout.lambda_handler` | api, env `CHECKOUT_QUEUE_URL`, `TICKET_SECRET` |
| `ticketing-order` | `order.lambda_handler` | api |
| `ticketing-scan` | `scan.lambda_handler` | api, env `TICKET_SECRET` |
| `ticketing-stats` | `stats.lambda_handler` | api |
| `ticketing-web` | `web.lambda_handler` | api |
| `ticketing-worker` | `worker.lambda_handler` | worker, env `SES_FROM_EMAIL`, timeout 10 s, SQS trigger on `ticketing-checkout` (batch size 1) |

`TICKET_SECRET` has to be the same on checkout and scan. Make one with `python3 -c "import secrets; print(secrets.token_urlsafe(32))"` and keep it out of git.

**API Gateway**: a REST API with Lambda proxy integration on each route, deployed to a stage named `prod`.

| Resource | Method | Function |
|---|---|---|
| `/` | GET | `ticketing-web` |
| `/events/{event_id}/holds` | POST | `ticketing-hold` |
| `/events/{event_id}/holds/{hold_id}/checkout` | POST | `ticketing-checkout` |
| `/events/{event_id}/seats` | GET | `ticketing-seats` |
| `/events/{event_id}/stats` | GET | `ticketing-stats` |
| `/orders/{order_id}` | GET | `ticketing-order` |
| `/tickets/scan` | POST | `ticketing-scan` |

## Deploy

```bash
rm -rf build && cp -r server build && pip install pymysql -t build
cd build && zip -r ../server.zip . -x "__pycache__/*" && cd ..
for name in hold seats checkout order scan stats web worker; do
  aws lambda update-function-code --function-name ticketing-$name --zip-file fileb://server.zip --query FunctionName
done
```

## Run

Put your invoke URL in `client/ticketing-client-config.ini`, under `[client]` as `webservice` (no trailing slash). Run the client from the `client` folder (it writes errors to `log.txt` in the current folder). Then:

```bash
pip install boto3 requests
cd client
python3 ../scripts/seed.py  # uses your AWS credentials
python3 client.py           # seats, stats, hold, checkout, order, two scans
python3 demo.py buy avengers-doomsday matt 2 you@example.com   # email is optional
python3 demo.py seats avengers-doomsday
python3 tests.py            # run right after seed.py (before client.py)
```

Web page: open your invoke URL with a trailing slash, e.g. `https://abc123.execute-api.us-east-2.amazonaws.com/prod/`.

## Demo

Run these from the `client` folder. Make the events by changing `event_id` and `mode` in `scripts/seed.py` and running it (`python3 ../scripts/seed.py`), e.g. `correct-1` and `naive-1`. Re-running it on an event wipes that event's orders and seats, so it starts fresh. The `&` runs commands at the same time.

10 buyers at once:

```bash
for i in $(seq 10); do python3 demo.py buy naive-1 bot-$i 2 & done; wait
python3 demo.py stats naive-1
```

One hold, two checkouts at once (naive sells the seats twice, correct sells them once):

```bash
python3 demo.py hold naive-1 matt 2      # copy the hold_id
python3 demo.py checkout naive-1 HOLD_ID matt & python3 demo.py checkout naive-1 HOLD_ID matt & wait
python3 demo.py stats naive-1            # double_booked shows the seats
```

Two gates scan the same ticket at once (one ADMIT, one ALREADY_USED):

```bash
python3 demo.py scan 'CODE' north & python3 demo.py scan 'CODE' south & wait
```

Server unit tests (need `pymysql` installed, no database), from the top folder: `python3 -m unittest discover -s tests -v`

## Known limits

- Everyone computes the same best seats, so many buyers at once collide. A hold makes one try: if another buyer gets a seat first, it returns "seats taken, try again" (and counts a conflict), even though other seats may still be free.
- No login: the buyer ID is whatever the client sends.
- Every row in an event has the same number of seats.
