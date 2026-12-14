"""The store in S3: a bucket, and optionally a prefix inside it (s3://BUCKET/PREFIX).

Credentials and region come from boto3's usual places (the environment, ~/.aws, an instance's
role). The conditional writes are S3's own: PutObject with If-None-Match: * or If-Match: ETag,
refused with 412 Precondition Failed, or 409 when another write is in flight."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

from st.errors import NotFound
from st.release.store import ABSENT, Conflict, Listed, Progress

LOST = {"PreconditionFailed", "ConditionalRequestConflict", "412", "409"}
GONE = {"NoSuchKey", "404", "NotFound"}


def _code(e: ClientError) -> str:
    return str(e.response.get("Error", {}).get("Code", ""))


class S3Store:
    def __init__(self, bucket: str, prefix: str = "", client=None):
        self.bucket = bucket
        self.prefix = prefix.strip("/") + "/" if prefix.strip("/") else ""
        self.client = client or boto3.client("s3")

    def __str__(self) -> str:
        return f"s3://{self.bucket}/{self.prefix}"

    def read(self, key: str) -> tuple[bytes, str]:
        try:
            r = self.client.get_object(Bucket=self.bucket, Key=self.prefix + key)
        except ClientError as e:
            if _code(e) in GONE:
                raise NotFound(f"{key} isn't in {self}") from e
            raise
        return r["Body"].read(), r["ETag"]

    def write(self, key: str, data: bytes, expect: str | None = None) -> None:
        condition = {} if expect is None else {"IfNoneMatch": "*"} if expect == ABSENT else {"IfMatch": expect}
        try:
            self.client.put_object(Bucket=self.bucket, Key=self.prefix + key, Body=data,
                                   ContentType="application/json", **condition)
        except ClientError as e:
            if _code(e) in LOST:
                raise Conflict(f"{key} was written by someone else") from e
            raise

    def upload(self, key: str, path: Path, progress: Progress | None = None) -> None:
        self.client.upload_file(str(path), self.bucket, self.prefix + key, Callback=progress)

    def download(self, key: str, path: Path, progress: Progress | None = None) -> None:
        try:
            self.client.download_file(self.bucket, self.prefix + key, str(path), Callback=progress)
        except ClientError as e:
            if _code(e) in GONE:
                raise NotFound(f"{key} isn't in {self}") from e
            raise

    def objects(self, prefix: str) -> Iterator[Listed]:
        pages = self.client.get_paginator("list_objects_v2").paginate(Bucket=self.bucket, Prefix=self.prefix + prefix)
        for page in pages:
            for o in page.get("Contents", []):
                yield Listed(o["Key"][len(self.prefix):], o["Size"], o["LastModified"].timestamp())

    def delete(self, keys: list[str]) -> None:
        for i in range(0, len(keys), 1000):                 # S3 takes 1,000 keys a request
            objects = [{"Key": self.prefix + k} for k in keys[i:i + 1000]]
            self.client.delete_objects(Bucket=self.bucket, Delete={"Objects": objects, "Quiet": True})
