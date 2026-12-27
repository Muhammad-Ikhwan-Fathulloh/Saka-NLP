from unittest.mock import MagicMock, patch

import saka


@patch('requests.get')
def test_default_tidak_mengakses_jaringan(mock_get):
    result = saka.query_kbbi("tanggung jawab")
    mock_get.assert_not_called()
    assert result["status"] == "offline"
    assert result["definitions"] == []
    assert result["url"] == "https://kbbi.kemendikdasmen.go.id/entri/tanggung%20jawab"


@patch('requests.get')
def test_online_opt_in(mock_get):
    mock_get.return_value = MagicMock(
        text='<div id="desc"><div id="d1"><b>contoh</b> <em>n</em> arti pertama; arti kedua</div></div>')
    result = saka.query_kbbi("contoh", use_online=True)
    assert result["status"] == "found"
    assert result["definitions"] == ["arti pertama", "arti kedua"]
    assert mock_get.call_args.kwargs["headers"]["User-Agent"] == "saka-nlp"


@patch('requests.get')
def test_kata_di_escape_di_url(mock_get):
    mock_get.return_value = MagicMock(text='')
    saka.query_kbbi("../a?b", use_online=True)
    assert mock_get.call_args.args[0] == "https://kbbi.web.id/..%2Fa%3Fb"
