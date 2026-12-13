"""Work claims from the command line."""

import sys
import uuid
from io import TextIOWrapper

import httpx

from agent import main


def waiting_claims(http: httpx.Client) -> list[str]:
    """Return the ids of the waiting claims, in queue order."""
    claims = http.get("/api/claims").json()
    return [claim["claim_id"] for claim in claims if claim["status"] == "waiting"]


def start(argv: list[str]) -> None:
    """Work the claims named on the command line, or every waiting claim."""
    if isinstance(sys.stdout, TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    if argv:
        claim_ids = argv
    else:
        with main.backend() as http:
            claim_ids = waiting_claims(http)
    for claim_id in claim_ids:
        reply = main.run(claim_id, uuid.uuid4().hex)
        print(f"{claim_id}: {reply}")


if __name__ == "__main__":
    start(sys.argv[1:])
