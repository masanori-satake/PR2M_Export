"""http_client モジュールのスモークテスト。インポートと基本機能を検証する。"""

from unittest.mock import MagicMock, patch

import pytest

from pr2m_export.http_client import HttpClient


class TestHttpClientImport:
    """HttpClient モジュールのインポートと初期化の検証。"""

    def test_import_module(self):
        """モジュールが正常にインポートできることを検証する。"""
        from pr2m_export import http_client

        assert hasattr(http_client, "HttpClient")

    def test_instantiate_client(self):
        """HttpClient がトークンを受け取りインスタンス化できることを検証する。"""
        client = HttpClient(token="test-token")
        assert client is not None

    def test_instantiate_with_proxy(self):
        """HttpClient がプロキシ付きでインスタンス化できることを検証する。"""
        client = HttpClient(token="test-token", proxy="http://proxy:8080")
        assert client is not None

    def test_instantiate_with_max_retries(self):
        """HttpClient がリトライ回数指定でインスタンス化できることを検証する。"""
        client = HttpClient(token="test-token", max_retries=5)
        assert client is not None


class TestHttpClientBearerToken:
    """Bearer トークンがヘッダーに設定されることの検証。"""

    def test_bearer_token_in_header(self):
        """Authorization ヘッダーに Bearer トークンが設定されることを検証する。"""
        client = HttpClient(token="my-secret-token")
        assert client._session.headers["Authorization"] == "Bearer my-secret-token"


class TestHttpClientGet:
    """HTTP GET リクエストの基本動作検証。"""

    @patch("pr2m_export.http_client.requests.Session.get")
    def test_successful_get(self, mock_get):
        """正常な GET リクエストが JSON レスポンスを返すことを検証する。"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"key": "value"}
        mock_get.return_value = mock_response

        client = HttpClient(token="test-token")
        result = client.get("http://example.com/api")

        assert result == {"key": "value"}

    @patch("pr2m_export.http_client.requests.Session.get")
    def test_4xx_error_exits(self, mock_get):
        """4xx エラーで SystemExit が送出されることを検証する。"""
        mock_response = MagicMock()
        mock_response.status_code = 401
        mock_response.reason = "Unauthorized"
        mock_get.return_value = mock_response

        client = HttpClient(token="bad-token")

        with pytest.raises(SystemExit):
            client.get("http://example.com/api")

    @patch("pr2m_export.http_client.time.sleep")
    @patch("pr2m_export.http_client.requests.Session.get")
    def test_5xx_error_retries_then_exits(self, mock_get, mock_sleep):
        """5xx エラーでリトライ後に SystemExit が送出されることを検証する。"""
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.reason = "Internal Server Error"
        mock_get.return_value = mock_response

        client = HttpClient(token="test-token", max_retries=2)

        with pytest.raises(SystemExit):
            client.get("http://example.com/api")

        # max_retries=2 なので、初回 + 2回リトライ = 合計3回呼ばれる
        assert mock_get.call_count == 3

    @patch("pr2m_export.http_client.time.sleep")
    @patch("pr2m_export.http_client.requests.Session.get")
    def test_5xx_recovery_on_retry(self, mock_get, mock_sleep):
        """5xx エラー後にリトライで成功することを検証する。"""
        mock_fail = MagicMock()
        mock_fail.status_code = 500
        mock_fail.reason = "Internal Server Error"

        mock_success = MagicMock()
        mock_success.status_code = 200
        mock_success.json.return_value = {"recovered": True}

        mock_get.side_effect = [mock_fail, mock_success]

        client = HttpClient(token="test-token", max_retries=3)
        result = client.get("http://example.com/api")

        assert result == {"recovered": True}
        assert mock_get.call_count == 2
