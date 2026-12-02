import os


def lambda_handler(event, context):
    path = os.path.join(os.path.dirname(__file__), "web", "index.html")
    with open(path, encoding="utf-8") as infile:
        page = infile.read()

    return {
        "statusCode": 200,
        "headers": {"Content-Type": "text/html; charset=utf-8"},
        "body": page,
    }
