import httpx
import pytest

from app.services.wikipedia import (
    AmbiguousTitleError,
    PageNotFoundError,
    UpstreamError,
    UpstreamTimeoutError,
    WikipediaClient,
)

SUMMARY = {
    "type": "standard",
    "title": "Python (programming language)",
    "extract": "Python is a high-level programming language.",
    "content_urls": {
        "desktop": {
            "page": "https://en.wikipedia.org/wiki/Python_(programming_language)"
        }
    },
}


def make_client(handler, max_retries=2):
    return WikipediaClient(
        transport=httpx.MockTransport(handler),
        max_retries=max_retries,
        retry_delay=0,  # no real waiting in tests
    )


async def test_fetch_summary_success():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=SUMMARY)

    summary = await make_client(handler).fetch_summary("Python (programming language)")

    assert summary.title == "Python (programming language)"
    assert summary.extract.startswith("Python is")
    assert summary.url.endswith("Python_(programming_language)")
    assert len(requests) == 1
    assert requests[0].url.path == (
        "/api/rest_v1/page/summary/Python_(programming_language)"
    )
    assert "DocuMind" in requests[0].headers["user-agent"]


async def test_page_not_found_is_not_retried():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(404, json={"title": "Not found."})

    with pytest.raises(PageNotFoundError):
        await make_client(handler).fetch_summary("Nope")
    assert len(calls) == 1


async def test_disambiguation_page_rejected():
    def handler(request):
        return httpx.Response(
            200, json={"type": "disambiguation", "title": "Python", "extract": "x"}
        )

    with pytest.raises(AmbiguousTitleError):
        await make_client(handler).fetch_summary("Python")


async def test_retries_then_succeeds():
    calls = []

    def handler(request):
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(503)
        return httpx.Response(200, json=SUMMARY)

    summary = await make_client(handler).fetch_summary("Python")
    assert summary.title == "Python (programming language)"
    assert len(calls) == 2


async def test_gives_up_after_max_retries():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(503)

    with pytest.raises(UpstreamError):
        await make_client(handler, max_retries=2).fetch_summary("Python")
    assert len(calls) == 3  # first try + 2 retries


async def test_timeout_raises_timeout_error():
    calls = []

    def handler(request):
        calls.append(request)
        raise httpx.ReadTimeout("too slow")

    with pytest.raises(UpstreamTimeoutError):
        await make_client(handler, max_retries=1).fetch_summary("Python")
    assert len(calls) == 2


async def test_invalid_json_raises_upstream_error():
    def handler(request):
        return httpx.Response(200, text="this is not json")

    with pytest.raises(UpstreamError):
        await make_client(handler).fetch_summary("Python")