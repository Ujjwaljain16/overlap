import httpx

from scripts.hunter_compare import find


def client_returning(status: int, body: dict) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(status, json=body)))


def test_found_address_is_read_with_its_score_and_status():
    body = {"data": {"email": "Asha@Example.in", "score": 91, "verification": {"status": "valid"},
                     "sources": [{"uri": "https://example.in/team"}]}}
    got = find(client_returning(200, body), "Asha Verma", "example.in")
    assert got == {"email": "asha@example.in", "score": 91, "status": "valid", "sources": 1}


def test_no_address_counts_as_not_found():
    assert find(client_returning(200, {"data": {"email": None}}), "Asha Verma", "example.in") == {"email": None}
    assert find(client_returning(404, {"errors": []}), "Asha", "example.in") == {"email": None}
