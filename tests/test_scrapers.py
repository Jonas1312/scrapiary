from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import httpx2
import pytest

from scrapiary.adapters.scrapers.abdellatif import AbdellatifScraper
from scrapiary.adapters.scrapers.anthropic_engineering import AnthropicEngineeringScraper
from scrapiary.adapters.scrapers.claude_blog import ClaudeBlogScraper
from scrapiary.adapters.scrapers.claude_cookbook import ClaudeCookbookScraper
from scrapiary.adapters.scrapers.common import canonicalize_url
from scrapiary.adapters.scrapers.cursor_blog import CursorBlogScraper
from scrapiary.adapters.scrapers.detachhead import DetachHeadScraper
from scrapiary.adapters.scrapers.dottxt import DotTxtScraper
from scrapiary.adapters.scrapers.humanlayer import HumanLayerScraper
from scrapiary.adapters.scrapers.jacob_padilla import JacobPadillaScraper
from scrapiary.adapters.scrapers.langfuse import LangfuseChangelogScraper
from scrapiary.adapters.scrapers.openai_api_changelog import OpenAIAPIChangelogScraper
from scrapiary.adapters.scrapers.openai_cookbook import OpenAICookbookScraper
from scrapiary.adapters.scrapers.orca import OrcaChangelogScraper
from scrapiary.adapters.scrapers.parth_sareen import ParthSareenScraper
from scrapiary.adapters.scrapers.sunny_bak import SunnyBakScraper
from scrapiary.adapters.scrapers.userjot import UserJotBlogScraper
from scrapiary.adapters.scrapers.zero_byte import ZeroByteScraper

FIXTURES = Path(__file__).parent / "fixtures"


def fixture_client(filename: str) -> httpx2.AsyncClient:
    html = (FIXTURES / filename).read_text(encoding="utf-8")

    return html_client(html)


def html_client(html: str) -> httpx2.AsyncClient:
    async def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, text=html, request=request)

    return httpx2.AsyncClient(transport=httpx2.MockTransport(handler))


def test_canonicalize_url_removes_only_known_tracking_parameters() -> None:
    result = canonicalize_url(
        "https://Example.COM/blog/",
        "../post?id=42&utm_source=email&custom=yes#comments",
    )

    assert result == "https://example.com/post?id=42&custom=yes"


@pytest.mark.asyncio
async def test_zero_byte_scraper_enriches_listing_items_from_article_pages() -> None:
    pages = {
        "https://0byte.io/": "0byte.html",
        "https://0byte.io/articles/new.html": "0byte_new_article.html",
        "https://0byte.io/articles/older.html?id=42": "0byte_older_article.html",
    }

    async def handler(request: httpx2.Request) -> httpx2.Response:
        filename = pages[str(request.url)]
        html = (FIXTURES / filename).read_text(encoding="utf-8")
        return httpx2.Response(200, text=html, request=request)

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(handler)) as client:
        items = await ZeroByteScraper(client).scrape()

    assert [item.title for item in items] == ["New article", "Older article"]
    assert [item.url for item in items] == [
        "https://0byte.io/articles/new.html",
        "https://0byte.io/articles/older.html?id=42",
    ]
    assert items[0].published_at == datetime(2026, 5, 7, tzinfo=UTC)
    assert items[0].description == (
        "This is the useful introduction to the new article. It becomes the feed summary."
    )
    assert items[1].published_at == datetime(2025, 1, 21, tzinfo=UTC)
    assert items[1].description == "The older article summary."


@pytest.mark.asyncio
async def test_abdellatif_scraper_extracts_articles() -> None:
    async with fixture_client("abdellatif.html") as client:
        items = await AbdellatifScraper(client).scrape()

    assert [item.title for item in items] == [
        "The Next Coding Interface is a Canvas",
        "Hackable Software",
    ]
    assert items[0].url == "https://blog.abdellatif.io/the-next-coding-interface-is-a-canvas"
    assert items[0].published_at == datetime(2026, 3, 6, tzinfo=UTC)
    assert items[0].author == "Abdellatif Abdelfattah"


@pytest.mark.asyncio
async def test_dottxt_scraper_extracts_articles() -> None:
    async with fixture_client("dottxt.html") as client:
        items = await DotTxtScraper(client).scrape()

    assert [item.title for item in items] == ["A new post", "An older post"]
    assert items[0].url == "https://blog.dottxt.ai/new-post.html"
    assert items[0].published_at == datetime(2026, 6, 22, tzinfo=UTC)
    assert items[0].author == ".txt team"


@pytest.mark.asyncio
async def test_cursor_blog_scraper_includes_security_notice() -> None:
    async with fixture_client("cursor_blog.html") as client:
        items = await CursorBlogScraper(client).scrape()

    assert [item.title for item in items] == [
        "Security notice — malicious version of Anthropic.claude-code (2.1.313) identified "
        "in the Cursor Extension Marketplace",
        "Introducing the Agent SDK",
    ]
    assert items[0].url == ("https://cursor.com/blog/claude-code-extension-security-notice")
    assert items[0].published_at == datetime(2026, 10, 29, 12, tzinfo=UTC)
    assert items[0].author == "Cursor"


@pytest.mark.asyncio
async def test_given_resource_cards_when_scraping_claude_then_duplicates_are_removed() -> None:
    # Given
    async with fixture_client("claude_blog.html") as client:
        # When
        items = await ClaudeBlogScraper(client).scrape()

    # Then
    assert [item.title for item in items] == ["A new Claude post", "An older Claude post"]
    assert items[0].url == "https://claude.com/resources/articles/new-post"
    assert items[0].published_at == datetime(2026, 9, 17, tzinfo=UTC)
    assert items[0].description == "The newest Claude article."
    assert items[0].author == "Anthropic"


@pytest.mark.asyncio
async def test_openai_cookbook_scraper_extracts_recipe_list_without_featured_duplicates() -> None:
    async with fixture_client("openai_cookbook.html") as client:
        items = await OpenAICookbookScraper(client).scrape()

    assert [item.title for item in items] == ["A new recipe", "An older recipe"]
    assert items[0].url == "https://developers.openai.com/cookbook/examples/new-recipe"
    assert items[0].published_at == datetime(2026, 9, 14, tzinfo=UTC)


@pytest.mark.asyncio
async def test_openai_api_changelog_scraper_keeps_entry_content_and_same_day_items() -> None:
    async with fixture_client("openai_api_changelog.html") as client:
        items = await OpenAIAPIChangelogScraper(client).scrape()

    assert [item.title for item in items] == [
        "Feature: Released GPT-6 Sol and GPT-6 Luna.",
        "Update: Added API key expiration controls.",
    ]
    assert [item.published_at for item in items] == [
        datetime(2026, 9, 22, tzinfo=UTC),
        datetime(2026, 9, 22, tzinfo=UTC),
    ]
    assert items[0].url != items[1].url
    assert items[0].url.startswith("https://developers.openai.com/api/docs/changelog#2026-09-22-")
    assert items[0].description == (
        '<p>Released <a href="https://developers.openai.com/api/docs/models/gpt-6-sol">'
        "GPT-6 Sol</a> and GPT-6 Luna.</p><ul><li>Text and image input</li></ul>"
    )
    assert items[0].author == "OpenAI"


@pytest.mark.asyncio
async def test_jacob_padilla_scraper_reads_exact_dates_from_articles() -> None:
    pages = {
        "https://jacobpadilla.com/writing": """
            <ul><li class="writing-entry">
              <a href="/writing/asyncio-protocols">Asyncio protocols</a>
            </li></ul>
        """,
        "https://jacobpadilla.com/writing/asyncio-protocols": """
            <p>Posted on <time datetime="2025-07-01T19:23:44Z">July 1, 2025</time></p>
        """,
    }

    async def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, text=pages[str(request.url)], request=request)

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(handler)) as client:
        items = await JacobPadillaScraper(client).scrape()

    assert items[0].title == "Asyncio protocols"
    assert items[0].published_at == datetime(2025, 7, 1, 19, 23, 44, tzinfo=UTC)


@pytest.mark.asyncio
async def test_langfuse_scraper_uses_dates_from_canonical_paths() -> None:
    html = """
      <a class="group relative" href="/changelog/2026-09-07-evaluator-backfills">
        <h3>Run evaluators on historical observations</h3>
      </a>
    """
    async with html_client(html) as client:
        items = await LangfuseChangelogScraper(client).scrape()

    assert items[0].url == ("https://langfuse.com/changelog/2026-09-07-evaluator-backfills")
    assert items[0].published_at == datetime(2026, 9, 7, tzinfo=UTC)


@pytest.mark.asyncio
async def test_parth_sareen_scraper_combines_section_year_and_item_date() -> None:
    html = """
      <section class="year-section" data-year="2025">
        <a class="writings-item" href="/writings/sampling/">
          <span class="writings-item-date">Sep 10</span>
          <span class="writings-item-title">Sampling and structured outputs</span>
          <p class="writings-item-dek">What sampling actually does.</p>
        </a>
      </section>
    """
    async with html_client(html) as client:
        items = await ParthSareenScraper(client).scrape()

    assert items[0].published_at == datetime(2025, 9, 10, tzinfo=UTC)
    assert items[0].description == "What sampling actually does."


@pytest.mark.asyncio
async def test_claude_cookbook_scraper_enriches_monthly_rows_with_exact_dates() -> None:
    pages = {
        "https://platform.claude.com/cookbook/": """
          <table><tbody><tr>
            <td>
              <a href="/cookbook/scheduled-reviewer"></a>
              <span class="font-medium text-primary">Build a scheduled reviewer</span>
              <p class="text-body">A read-only review agent.</p>
            </td>
          </tr></tbody></table>
        """,
        "https://platform.claude.com/cookbook/scheduled-reviewer": """
          <header><a href="/cookbook/">Claude Cookbook</a></header>
          <header class="mb-12">
            <img alt="Cody Anthony">
            <div class="text-body text-secondary">Published on August 26, 2026</div>
          </header>
        """,
    }

    async def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, text=pages[str(request.url)], request=request)

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(handler)) as client:
        items = await ClaudeCookbookScraper(client).scrape()

    assert items[0].published_at == datetime(2026, 8, 26, tzinfo=UTC)
    assert items[0].author == "Cody Anthony"
    assert items[0].description == "A read-only review agent."


@pytest.mark.asyncio
async def test_anthropic_engineering_enriches_featured_article_date() -> None:
    pages = {
        "https://www.anthropic.com/engineering": """
          <article class="ArticleList_featured">
            <a href="/engineering/how-we-contain-claude">
              <h2>How we contain Claude</h2>
              <p class="ArticleList_summary">How Anthropic limits blast radius.</p>
            </a>
          </article>
          <article class="ArticleList_article">
            <a href="/engineering/managed-agents">
              <h3>Scaling Managed Agents</h3>
              <div class="ArticleList_date">Apr 08, 2026</div>
            </a>
          </article>
        """,
        "https://www.anthropic.com/engineering/how-we-contain-claude": """
          <p class="HeroEngineering_date">Published May 25, 2026</p>
        """,
    }

    async def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, text=pages[str(request.url)], request=request)

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(handler)) as client:
        items = await AnthropicEngineeringScraper(client).scrape()

    assert [item.published_at for item in items] == [
        datetime(2026, 5, 25, tzinfo=UTC),
        datetime(2026, 4, 8, tzinfo=UTC),
    ]


@pytest.mark.asyncio
async def test_anthropic_engineering_extracts_current_research_cards() -> None:
    html = """
      <article class="AssetItem-module-scss-module__nUeDbq__article">
        <time class="AssetItem-module-scss-module__nUeDbq__date">Oct 13, 2026</time>
        <h3 class="AssetItem-module-scss-module__nUeDbq__metaTitle">
          <a href="/research/redesigning-source-control">
            Redesigning source control at Anthropic
          </a>
        </h3>
      </article>
    """
    async with html_client(html) as client:
        items = await AnthropicEngineeringScraper(client).scrape()

    assert [item.title for item in items] == ["Redesigning source control at Anthropic"]
    assert items[0].url == "https://www.anthropic.com/research/redesigning-source-control"
    assert items[0].published_at == datetime(2026, 10, 13, tzinfo=UTC)
    assert items[0].author == "Anthropic"


@pytest.mark.asyncio
async def test_humanlayer_scraper_extracts_metadata_and_summary() -> None:
    html = """
      <a class="block py-2 group" href="/blog/show-me-skill">
        <h2>show-me</h2>
        <p class="text-sm">Dex · August 12, 2026 · 7 min read</p>
        <div><p>A coding-agent skill for compact visuals.</p></div>
      </a>
    """
    async with html_client(html) as client:
        items = await HumanLayerScraper(client).scrape()

    assert items[0].published_at == datetime(2026, 8, 12, tzinfo=UTC)
    assert items[0].author == "Dex"
    assert items[0].description == "A coding-agent skill for compact visuals."


@pytest.mark.asyncio
async def test_sunny_bak_scraper_extracts_real_dates() -> None:
    html = """
      <div class="post-list"><a href="/blog/schemas">
        <p>August 7, 2026</p><p>Standardizing AI Observability</p>
      </a></div>
    """
    async with html_client(html) as client:
        items = await SunnyBakScraper(client).scrape()

    assert items[0].published_at == datetime(2026, 8, 7, tzinfo=UTC)


@pytest.mark.asyncio
async def test_given_blog_cards_when_scraping_userjot_then_all_articles_are_kept() -> None:
    # Given
    html = """
      <a href="/blog/support-and-feedback-tools-for-saas">
        <div>Image</div>
        <p><span>Product</span><time datetime="2026-11-30">November 30, 2026</time></p>
        <h2>Best Support and Feedback Tools for SaaS Teams (2026)</h2><p>A tools guide.</p>
      </a>
      <a href="/blog/feedback-board">
        <div>Image</div>
        <p><span>Product</span><time datetime="2026-02-08">February 8, 2026</time></p>
        <h3>What Is a Feedback Board?</h3>
      </a>
    """
    async with html_client(html) as client:
        # When
        items = await UserJotBlogScraper(client).scrape()

    # Then
    assert [item.title for item in items] == [
        "Best Support and Feedback Tools for SaaS Teams (2026)",
        "What Is a Feedback Board?",
    ]
    assert items[0].url == "https://userjot.com/blog/support-and-feedback-tools-for-saas"
    assert items[0].published_at == datetime(2026, 11, 30, tzinfo=UTC)
    assert items[0].description == "A tools guide."
    assert items[1].description is None


@pytest.mark.asyncio
async def test_given_post_excerpts_when_scraping_detachhead_then_articles_are_extracted() -> None:
    # Given
    html = """
      <article class="md-post md-post--excerpt">
        <header><time datetime="2026-11-24 00:00:00+00:00">November 24, 2026</time></header>
        <div class="md-post__content md-typeset">
          <h2><a href="2026/11/24/state-of-typing/">State of typing</a></h2>
          <h3><a href="2026/11/24/state-of-typing/#tldr">TL;DR</a></h3>
          <p>Basedpyright is now in maintenance mode:</p>
        </div>
      </article>
    """
    async with html_client(html) as client:
        # When
        items = await DetachHeadScraper(client).scrape()

    # Then
    assert [item.title for item in items] == ["State of typing"]
    assert items[0].url == (
        "https://detachhead.codeberg.page/workproperly/blog/2026/11/24/state-of-typing/"
    )
    assert items[0].published_at == datetime(2026, 11, 24, tzinfo=UTC)
    assert items[0].description == "Basedpyright is now in maintenance mode:"


@pytest.mark.asyncio
async def test_given_same_day_releases_when_scraping_orca_then_each_release_is_an_item() -> None:
    # Given
    html = """
      <section class="mb-16">
        <div><h2 class="text-sm">December 4, 2026</h2><div></div></div>
        <div class="pb-10">
          <a class="block text-xl" href="/changelog/1-4-286">Copilot in chat</a>
          <a class="inline-block text-sm" href="/changelog/1-4-286">Version <!-- -->1.4.286</a>
          <ul class="list-disc"><li class="text-[15px]">Use Copilot in chat</li></ul>
          <a class="inline-flex" href="/changelog/1-4-286">Read more →</a>
        </div>
        <div class="pb-10">
          <a class="block text-xl" href="/changelog/1-4-284">A simpler workspace view</a>
          <a class="inline-block text-sm" href="/changelog/1-4-284">Version <!-- -->1.4.284</a>
        </div>
      </section>
    """
    async with html_client(html) as client:
        # When
        items = await OrcaChangelogScraper(client).scrape()

    # Then
    assert [item.title for item in items] == ["Copilot in chat", "A simpler workspace view"]
    assert items[0].url == "https://orca.dev/changelog/1-4-286"
    assert items[0].published_at == datetime(2026, 12, 4, tzinfo=UTC)
    assert items[0].description == ("<p>Version 1.4.286</p><ul><li>Use Copilot in chat</li></ul>")
    assert items[0].author == "Orca"
    assert items[1].description == "<p>Version 1.4.284</p>"


@pytest.mark.asyncio
async def test_given_undated_article_when_scraping_claude_then_date_error_is_raised() -> None:
    # Given
    html = """
        <a href="/resources/articles/undated">
          <span>Article</span>
          <h3>Undated article</h3>
        </a>
    """
    async with html_client(html) as client:
        # When / Then
        with pytest.raises(RuntimeError, match="publication date not found"):
            await ClaudeBlogScraper(client).scrape()


@pytest.mark.asyncio
async def test_scraper_reports_a_layout_change_instead_of_publishing_an_empty_feed() -> None:
    async with html_client("<html><body>No articles here</body></html>") as client:
        with pytest.raises(RuntimeError, match="page layout may have changed"):
            await ZeroByteScraper(client).scrape()
