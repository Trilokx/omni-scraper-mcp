from omni_scraper.connectors.public_sources.scrape_creators import (
    ScrapeCreatorsConnector,
    _normalize_tiktok,
    _sum_numbers,
)


def test_scrapecreators_platform_prefix() -> None:
    connector = ScrapeCreatorsConnector()

    assert connector._parse_query("tiktok:AI agents") == (("tiktok",), "AI agents")
    assert connector._parse_query("platforms:tiktok,reddit|AI agents") == (
        ("tiktok", "reddit"),
        "AI agents",
    )


def test_normalize_tiktok_item() -> None:
    document = _normalize_tiktok(
        {
            "aweme_id": "123",
            "desc": "AI agents automate work",
            "create_time": 1789910000,
            "share_url": "https://www.tiktok.com/@demo/video/123?is_from_webapp=1",
            "author": {"unique_id": "demo"},
            "statistics": {
                "play_count": 100,
                "digg_count": 10,
                "comment_count": 2,
                "share_count": 1,
            },
        },
        "AI agents",
    )

    assert document.source == "scrape_creators:tiktok"
    assert document.url == "https://www.tiktok.com/@demo/video/123"
    assert document.metrics.engagement == 113


def test_sum_numbers_ignores_invalid_values() -> None:
    assert _sum_numbers(1, "2", None, "bad") == 3