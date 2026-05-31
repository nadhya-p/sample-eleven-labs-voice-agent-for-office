"""Lambda authorizer — validates Bearer token against Secrets Manager."""

import os
import boto3

secrets = boto3.client("secretsmanager")
TOKEN_SECRET_ARN = os.environ["TOKEN_SECRET_ARN"]

# Cache the secret to avoid fetching on every invocation
_cached_token = None


def get_token():
    global _cached_token
    if _cached_token is None:
        resp = secrets.get_secret_value(SecretId=TOKEN_SECRET_ARN)
        _cached_token = resp["SecretString"]
    return _cached_token


def handler(event, context):
    token = event.get("authorizationToken", "")

    # Strip "Bearer " prefix if present
    if token.lower().startswith("bearer "):
        token = token[7:]

    if token == get_token():
        return generate_policy("Allow", event["methodArn"])

    return generate_policy("Deny", event["methodArn"])


def generate_policy(effect, resource):
    # Allow all methods/paths under this API so the authorizer
    # result can be cached across endpoints
    arn_parts = resource.split(":")
    region = arn_parts[3]
    account_id = arn_parts[4]
    api_gw_parts = arn_parts[5].split("/")
    api_id = api_gw_parts[0]
    stage = api_gw_parts[1]
    resource_arn = f"arn:aws:execute-api:{region}:{account_id}:{api_id}/{stage}/*"

    return {
        "principalId": "elevenlabs-agent",
        "policyDocument": {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Action": "execute-api:Invoke",
                    "Effect": effect,
                    "Resource": resource_arn,
                }
            ],
        },
    }
