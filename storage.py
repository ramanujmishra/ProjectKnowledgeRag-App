"""Optional S3 backup of the original uploaded files.

Turned on only when the S3_BUCKET environment variable is set. On AWS the
server's IAM role supplies the permissions, so no access keys are needed.
"""
import os

import boto3

BUCKET = os.getenv("S3_BUCKET")
PREFIX = "uploads/"


def enabled() -> bool:
    return bool(BUCKET)


def _client():
    return boto3.client("s3")


def _key(filename: str) -> str:
    return PREFIX + os.path.basename(filename)


def save(filename: str, data: bytes) -> None:
    if enabled():
        _client().put_object(Bucket=BUCKET, Key=_key(filename), Body=data)


def delete(filename: str) -> None:
    if enabled():
        _client().delete_object(Bucket=BUCKET, Key=_key(filename))


def load_all():
    """Yield (filename, bytes) for every backed-up file."""
    if not enabled():
        return
    s3 = _client()
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=BUCKET, Prefix=PREFIX):
        for obj in page.get("Contents", []):
            name = obj["Key"][len(PREFIX):]
            if name:
                yield name, s3.get_object(Bucket=BUCKET, Key=obj["Key"])["Body"].read()
