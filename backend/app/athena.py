import os
import time
import boto3
from botocore.exceptions import ClientError


class AthenaQueryError(Exception):
    pass


def _athena_client():
    region = os.getenv("AWS_REGION", "us-east-2")
    return boto3.client("athena", region_name=region)


def run_athena_query(sql: str, database: str, output: str, poll_seconds: float = 0.5, timeout_seconds: int = 60):
    client = _athena_client()

    try:
        start = client.start_query_execution(
            QueryString=sql,
            QueryExecutionContext={"Database": database},
            ResultConfiguration={"OutputLocation": output},
        )
    except ClientError as e:
        raise AthenaQueryError(str(e)) from e

    qid = start["QueryExecutionId"]
    deadline = time.time() + timeout_seconds

    while True:
        if time.time() > deadline:
            raise AthenaQueryError(f"Athena query timed out after {timeout_seconds}s (QueryExecutionId={qid})")

        resp = client.get_query_execution(QueryExecutionId=qid)
        state = resp["QueryExecution"]["Status"]["State"]

        if state == "SUCCEEDED":
            break
        if state in ("FAILED", "CANCELLED"):
            reason = resp["QueryExecution"]["Status"].get("StateChangeReason", "Unknown error")
            raise AthenaQueryError(f"Athena query {state}: {reason} (QueryExecutionId={qid})")

        time.sleep(poll_seconds)

    # Fetch results (first page only for now)
    results = client.get_query_results(QueryExecutionId=qid, MaxResults=1000)
    rows = results["ResultSet"]["Rows"]
    cols = [c["VarCharValue"] for c in rows[0]["Data"]]

    data_rows = []
    for r in rows[1:]:
        vals = []
        for cell in r["Data"]:
            vals.append(cell.get("VarCharValue"))
        data_rows.append(vals)

    return {"query_execution_id": qid, "columns": cols, "rows": data_rows}