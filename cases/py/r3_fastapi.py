"""Python framework counterpart of Listing 4: FastAPI binds the body to `appType: str`.
Usage: python r3_fastapi.py <json-body>"""
import json
import sys

from fastapi import Body, FastAPI, HTTPException
from starlette.testclient import TestClient  # fastapi.testclient re-exports this; old FastAPI lacks it

from _common import SINK, sink

app = FastAPI()


def validate_app_type(app_type: str) -> None:
    sink("appType", app_type)
    provided = app_type.lower()
    if provided not in ("webapp", "functionapp"):
        raise HTTPException(status_code=400, detail=f"Incorrect appType '{app_type}' provided.")


@app.post("/workflows/generate")
def generate(appType: str = Body(..., embed=True)):  # noqa: N803 - mirrors the TS listing
    validate_app_type(appType)
    return {"ok": True}


def main():
    client = TestClient(app, raise_server_exceptions=False)
    headers = {"content-type": "application/json"}
    try:  # httpx-based TestClient (Starlette >= 0.21)
        res = client.post("/workflows/generate", content=sys.argv[1], headers=headers)
    except TypeError:  # requests-based TestClient (older Starlette)
        res = client.post("/workflows/generate", data=sys.argv[1], headers=headers)
    sys.stdout.write(json.dumps({"status": res.status_code, "body": res.text[:500],
                                 "sink": SINK, "error": None}, default=repr) + "\n")


main()
