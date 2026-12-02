from app.application.query_rewrite import (
    expand_web_queries,
    is_live_price_query,
    normalize_price_rewrite,
)


def test_soft_price_signal():
    assert is_live_price_query("What is the gold rate today in mumbai")
    assert not is_live_price_query("Find my old Python notes")


def test_expand_generic_no_product_list():
    variants = expand_web_queries("organic avocado price today mumbai")
    assert variants
    assert any("avocado" in v.lower() for v in variants)


def test_normalize_price_rewrite():
    out = normalize_price_rewrite(
        "What is the gold rate today in mumbai",
        "gold rate mumbai",
    )
    assert "gold" in out.lower() or "mumbai" in out.lower()
