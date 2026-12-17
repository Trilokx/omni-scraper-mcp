from omni_scraper.connectors.apify_adapter import _actor_input, _normalize_google_place


def test_google_places_actor_input() -> None:
    payload = _actor_input("compass/crawler-google-places", "Installatiebedrijf Rotterdam", 5)

    assert payload["searchStringsArray"] == ["Installatiebedrijf Rotterdam"]
    assert payload["maxCrawledPlacesPerSearch"] == 5


def test_normalize_google_place() -> None:
    document = _normalize_google_place(
        {
            "placeId": "place-1",
            "title": "Example BV",
            "website": "https://example.nl",
            "phone": "+31100000000",
            "totalScore": 4.8,
            "reviewsCount": 120,
            "address": "Rotterdam",
            "categoryName": "Installatiebedrijf",
            "url": "https://maps.google.com/example",
        }
    )

    assert document.source == "apify:google_maps"
    assert document.title == "Example BV"
    assert document.url == "https://example.nl"
    assert document.metrics.engagement == 120
    assert document.raw_metadata["google_rating"] == 4.8