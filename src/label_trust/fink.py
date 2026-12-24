"""Talk to the Fink API and keep a copy of every reply."""

import hashlib
import json
import os
import time
from pathlib import Path

import requests

BASE_URL = "https://api.lsst.fink-portal.org/api/v1/"
TIMEOUT_S = 60
TRIES = 3


class FinkError(Exception):
    """Fink could not be reached, or answered with something that is not data."""


def _saved_path(endpoint: str, payload: dict, cache_dir: Path) -> Path:
    request = json.dumps([endpoint, payload], sort_keys=True)
    digest = hashlib.sha256(request.encode()).hexdigest()
    return Path(cache_dir) / endpoint / f"{digest}.json"


def _ask(endpoint: str, payload: dict):
    problem = None
    for attempt in range(TRIES):
        if attempt:
            time.sleep(2**attempt)
        try:
            reply = requests.post(BASE_URL + endpoint, json=payload, timeout=TIMEOUT_S)
        except requests.RequestException as error:
            problem = error
            continue
        if reply.status_code >= 500:
            problem = f"server error {reply.status_code}"
            continue
        # Any other refusal, such as "too many objects", will not improve on a retry.
        if reply.status_code >= 400:
            raise FinkError(f"{endpoint}: {reply.text[:300]}")
        try:
            body = reply.json()
        except ValueError:
            problem = "the reply was not JSON"
            continue
        if isinstance(body, dict):
            raise FinkError(f"{endpoint}: {body.get('text', body)}")
        if isinstance(body, list):
            return body
        problem = "the reply was not a list"
    raise FinkError(f"{endpoint}: no usable reply after {TRIES} tries ({problem})")


def post(endpoint: str, payload: dict, cache_dir: Path) -> list[dict]:
    """Return Fink's rows, from the saved copy if this was asked before."""
    path = _saved_path(endpoint, payload, cache_dir)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    rows = _ask(endpoint, payload)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Rename at the end, so a crash cannot leave half a file behind.
    unfinished = path.with_name(f"{path.stem}.{os.getpid()}.tmp")
    unfinished.write_text(json.dumps(rows), encoding="utf-8")
    unfinished.replace(path)
    return rows
