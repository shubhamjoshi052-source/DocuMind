import asyncio
from dataclasses import dataclass
from urllib.parse import quote

import httpx

BASE_URL = "https://en.wikipedia.org/api/rest_v1/page/summary"

#Wikimedia required a descriptive User-Agent with contact info. Edit the email.
USER_AGENT = (
    "DocuMind/0.1 "
    "(https://github.com/shubhamjoshi052-source/DocuMind; your-email@example.com)"
)


class WikipediaError(Exception):
    """Base case for everything that can go wrong talking to Wikipedia."""


class PageNotFoundError(WikipediaError):
    pass


class AmbiguousTitleError(WikipediaError):
    pass


class UpstreamError(WikipediaError):
    """Wikipedia is unreachable, erroring, or returned something unusable."""


class UpstreamTimeoutError(UpstreamError):
    pass



@dataclass(frozen=True)
class WikiSummary:
    title: str
    extract: str
    url: str


class WikipediaClient:
    def __init__(
            self,
            transport: httpx.AsyncBaseTransport | None = None,
            timeout: float = 5.0,
            max_retries: int = 2,
            retry_delay: float = 0.5,
    ):
        self._transport = transport
        self._timeout = httpx.Timeout(timeout, connect=3.0)
        self._max_retries = max_retries
        self._retry_delay = retry_delay


    async def fetch_summary(self, title: str) -> WikiSummary:
        slug = quote(title.strip().replace(" ", "_"), safe="")
        url = f"{BASE_URL}/{slug}"
        last_error: WikipediaError | None = None

        async with httpx.AsyncClient(
            timeout=self._timeout,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            follow_redirects=True,
            transport=self._transport,
        ) as client:
            for attempt in range(self._max_retries + 1):
                try:
                    response = await client.get(url)
                except httpx.TimeoutException:
                    last_error = UpstreamTimeoutError("Wikipedia timed out")
                except httpx.TransportError:
                    last_error = UpstreamError("Could not reach Wikipedia")
                else:
                    if response.status_code  == 200:
                        return self._parse(response)
                    if response.status_code == 404:
                        raise PageNotFoundError(title)
                    if response.status_code == 429 or response.status_code >= 500:
                        last_error = UpstreamError(
                            f"Wikipedia returned {response.status_code}"
                        )
                    else:
                        raise UpstreamError(
                            f"Unexpected status {response.status_code} from Wikipedia"
                        )

                if attempt < self._max_retries:
                    await asyncio.sleep(self._retry_delay * 2**attempt)

        raise last_error or UpstreamError("Wikipedia request failed")

    @staticmethod
    def _parse(response: httpx.Response) -> WikiSummary:
        try:
            data = response.json()
        except ValueError as exc:
            raise UpstreamError("Wikipedia returned invalid JSON") from exc 

        if not isinstance(data, dict):
            raise UpstreamError("Wikipedia returned an unexpected response")
        if data.get("type") == "disambiguation":
            raise AmbiguousTitleError(data.get("title", ""))

        title = data.get("title")
        extract = data.get("extract")
        if not title or not extract:
            raise UpstreamError("Wikipedia response was missing expected fields")

        page_url = ((data.get("content_urls") or {}).get("desktop") or {}).get("page", "")
        return WikiSummary(title=title, extract=extract, url=page_url)