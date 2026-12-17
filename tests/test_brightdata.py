from omni_scraper.connectors.brightdata_adapter import (
    _search_results,
    _unwrap_untrusted,
)


def test_unwrap_brightdata_untrusted_payload() -> None:
    wrapped = (
        "SECURITY NOTICE\n"
        "=====UNTRUSTED_abc_BEGIN=====\n"
        '{"organic": []}\n'
        "=====UNTRUSTED_abc_END====="
    )

    assert _unwrap_untrusted(wrapped) == '{"organic": []}'


def test_parse_brightdata_json_search_results() -> None:
    results = _search_results(
        '{"organic": [{"link": "https://example.com", "title": "Example", "description": "Demo"}]}'
    )

    assert results == [
        {"link": "https://example.com", "title": "Example", "description": "Demo"}
    ]