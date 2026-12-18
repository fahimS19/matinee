"""Where the files go: a local folder (DEV), S3 data-raw (PROD), Databricks."""

import json
import logging
import os
import urllib.parse
import urllib.request
from datetime import date
from typing import Any

logger = logging.getLogger("data_export")


class LocalStore:
    """DEV: files in a folder of the pod (ADR-065). Same never-overwrite rule as S3."""

    def __init__(self, root: str) -> None:
        self.root = root

    def put_new(self, key: str, body: bytes) -> bool:
        path = os.path.join(self.root, *key.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        try:
            # "x" = create, fail if the file exists.
            with open(path, "xb") as f:
                f.write(body)
        except FileExistsError:
            return False
        return True


def export_session(role_arn: str, region: str):
    """A boto3 session as role-export (ADR-031).

    The pod has no AWS keys: boto3 finds the server's instance role
    (role-ec2) through the instance metadata, and role-ec2 may only assume
    role-export, which may write data-raw and read the Databricks token.
    """
    import boto3  # imported here so the unit tests do not need boto3

    sts = boto3.client("sts", region_name=region)
    creds = sts.assume_role(RoleArn=role_arn, RoleSessionName="data-export")["Credentials"]
    return boto3.Session(
        aws_access_key_id=creds["AccessKeyId"],
        aws_secret_access_key=creds["SecretAccessKey"],
        aws_session_token=creds["SessionToken"],
        region_name=region,
    )


class S3Store:
    """PROD: s3://<bucket>/<key>, written only if the key does not exist yet."""

    def __init__(self, client: Any, bucket: str) -> None:
        self.client = client
        self.bucket = bucket

    def put_new(self, key: str, body: bytes) -> bool:
        from botocore.exceptions import ClientError

        try:
            # IfNoneMatch="*": S3 itself refuses the write (412) when the key
            # exists, so raw files can never be replaced, not even by a race.
            self.client.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=body,
                ContentType="application/json" if key.endswith(".json") else "text/csv",
                IfNoneMatch="*",
            )
        except ClientError as e:
            if e.response.get("Error", {}).get("Code") == "PreconditionFailed":
                return False
            raise
        return True


def read_token(session: Any, parameter: str) -> str:
    """The Databricks token from SSM, decrypted; never logged."""
    ssm = session.client("ssm")
    return ssm.get_parameter(Name=parameter, WithDecryption=True)["Parameter"]["Value"]


class DatabricksClient:
    """The two Databricks REST calls the export needs, with urllib only."""

    def __init__(self, host: str, token: str, opener=urllib.request.urlopen) -> None:
        self.host = host
        self.token = token
        self.opener = opener

    def _call(self, method: str, path: str, body: bytes | None, content_type: str) -> Any:
        request = urllib.request.Request(
            self.host + path,
            data=body,
            method=method,
            headers={"Authorization": f"Bearer {self.token}", "Content-Type": content_type},
        )
        with self.opener(request, timeout=60) as response:
            text = response.read()
        return json.loads(text) if text else None

    def upload(self, path: str, body: bytes) -> None:
        """Files API: PUT /api/2.0/fs/files/Volumes/...; overwrite, so a re-run can re-send."""
        quoted = urllib.parse.quote(path)
        self._call(
            "PUT", f"/api/2.0/fs/files{quoted}?overwrite=true", body, "application/octet-stream"
        )
        logger.info("uploaded to volume", extra={"fields": {"path": path, "bytes": len(body)}})

    def run_job(self, job_name: str, day: date) -> int:
        """Find the bundle's job by name and start it with the date parameter."""
        query = urllib.parse.urlencode({"name": job_name})
        jobs = self._call("GET", f"/api/2.2/jobs/list?{query}", None, "application/json") or {}
        found = jobs.get("jobs", [])
        if len(found) != 1:
            raise RuntimeError(
                f"expected one Databricks job named {job_name!r}, found {len(found)}"
            )
        body = {"job_id": found[0]["job_id"], "job_parameters": {"date": day.isoformat()}}
        answer = self._call(
            "POST", "/api/2.2/jobs/run-now", json.dumps(body).encode(), "application/json"
        )
        return int(answer["run_id"])
