from __future__ import annotations

from datetime import UTC, datetime

import httpx2
from bs4 import BeautifulSoup

from scrapiary.adapters.scrapers.common import canonicalize_url, strip_attributes
from scrapiary.domain import FeedItem


class OrcaChangelogScraper:
    slug = "orca-changelog"
    title = "Orca Changelog"
    home_url = "https://orca.dev/changelog"

    def __init__(self, client: httpx2.AsyncClient) -> None:
        self._client = client

    async def scrape(self) -> list[FeedItem]:
        response = await self._client.get(self.home_url)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        items: list[FeedItem] = []
        for section in soup.select("section"):
            date = section.select_one("h2")
            if date is None:
                continue
            published_at = datetime.strptime(date.get_text(" ", strip=True), "%B %d, %Y").replace(
                tzinfo=UTC
            )
            for link in section.select("a.block[href^='/changelog/']"):
                entry = link.parent
                version = entry.select_one("a.inline-block") if entry else None
                changes = entry.select_one("ul") if entry else None
                description = f"<p>{version.get_text(' ', strip=True)}</p>" if version else ""
                if changes is not None:
                    strip_attributes(changes, str(response.url))
                    description += str(changes)
                items.append(
                    FeedItem(
                        title=link.get_text(" ", strip=True),
                        url=canonicalize_url(str(response.url), str(link["href"])),
                        published_at=published_at,
                        description=description or None,
                        author="Orca",
                    )
                )
        if not items:
            raise RuntimeError("Orca Changelog: no entries found; the page layout may have changed")
        return items
