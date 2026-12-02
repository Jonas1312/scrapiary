from __future__ import annotations

from datetime import datetime

import httpx2
from bs4 import BeautifulSoup

from scrapiary.adapters.scrapers.common import canonicalize_url
from scrapiary.domain import FeedItem


class DetachHeadScraper:
    slug = "detachhead"
    title = "detachhead's blog"
    home_url = "https://detachhead.codeberg.page/workproperly/blog/"

    def __init__(self, client: httpx2.AsyncClient) -> None:
        self._client = client

    async def scrape(self) -> list[FeedItem]:
        response = await self._client.get(self.home_url)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        items: list[FeedItem] = []
        for post in soup.select("article.md-post"):
            link = post.select_one("h2 a[href]")
            if link is None:
                continue
            date = post.select_one("time[datetime]")
            if date is None or not isinstance(date.get("datetime"), str):
                raise RuntimeError("detachhead's blog: publication date not found")
            summary = post.select_one(".md-post__content p")
            items.append(
                FeedItem(
                    title=link.get_text(" ", strip=True),
                    url=canonicalize_url(str(response.url), str(link["href"])),
                    published_at=datetime.fromisoformat(str(date["datetime"])),
                    description=summary.get_text(" ", strip=True) if summary else None,
                    author="detachhead",
                )
            )
        if not items:
            raise RuntimeError(
                "detachhead's blog: no articles found; the page layout may have changed"
            )
        return items
