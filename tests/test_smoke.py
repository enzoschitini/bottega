def test_page_loads(js):
    assert js("document.title") == "Bottega"
