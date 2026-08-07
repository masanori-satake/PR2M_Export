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


class TestHttpClientGetHeaders:
    """get メソッドの headers パラメータ検証。"""

    @patch("pr2m_export.http_client.requests.Session.get")
    def test_custom_headers_passed_to_get(self, mock_get):
        """get にカスタム headers が渡されることを検証する。"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"ok": True}
        mock_get.return_value = mock_response

        client = HttpClient(token="test-token")
        custom_headers = {"Accept": "application/json"}
        client.get("http://example.com/api", headers=custom_headers)

        mock_get.assert_called_once_with(
            "http://example.com/api",
            params=None,
            headers=custom_headers,
        )

    @patch("pr2m_export.http_client.requests.Session.get")
    def test_headers_none_preserves_existing_behavior(self, mock_get):
        """get で headers=None の場合に既存動作が維持されることを検証する。"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"ok": True}
        mock_get.return_value = mock_response

        client = HttpClient(token="test-token")
        client.get("http://example.com/api")

        mock_get.assert_called_once_with(
            "http://example.com/api",
            params=None,
            headers=None,
        )


class TestHttpClientGetTextHeaders:
    """get_text メソッドの headers パラメータ検証。"""

    @patch("pr2m_export.http_client.requests.Session.get")
    def test_custom_headers_passed_to_get_text(self, mock_get):
        """get_text にカスタム headers が渡されることを検証する。"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "diff content"
        mock_get.return_value = mock_response

        client = HttpClient(token="test-token")
        custom_headers = {
            "Accept": "application/vnd.github.diff",
        }
        client.get_text(
            "http://example.com/api", headers=custom_headers
        )

        mock_get.assert_called_once_with(
            "http://example.com/api",
            params=None,
            headers=custom_headers,
        )

    @patch("pr2m_export.http_client.requests.Session.get")
    def test_headers_none_preserves_existing_behavior(self, mock_get):
        """get_text で headers=None の場合に既存動作が維持されることを検証する。"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "response text"
        mock_get.return_value = mock_response

        client = HttpClient(token="test-token")
        client.get_text("http://example.com/api")

        mock_get.assert_called_once_with(
            "http://example.com/api",
            params=None,
            headers=None,
        )


class TestHttpClientGetResponse:
    """get_response メソッドの動作検証。"""

    @patch("pr2m_export.http_client.requests.Session.get")
    def test_successful_get_response_returns_response_object(
        self, mock_get
    ):
        """正常な 2xx で Response オブジェクトを返すことを検証する。"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.headers = {"Link": "<url>; rel=\"next\""}
        mock_get.return_value = mock_response

        client = HttpClient(token="test-token")
        result = client.get_response("http://example.com/api")

        assert result is mock_response

    @patch("pr2m_export.http_client.requests.Session.get")
    def test_4xx_returns_response_without_exit(self, mock_get):
        """4xx エラーで SystemExit せず Response を返すことを検証する。"""
        mock_response = MagicMock()
        mock_response.status_code = 403
        mock_response.reason = "Forbidden"
        mock_response.headers = {"X-RateLimit-Remaining": "0"}
        mock_get.return_value = mock_response

        client = HttpClient(token="test-token")
        result = client.get_response("http://example.com/api")

        assert result is mock_response
        assert result.status_code == 403

    @patch("pr2m_export.http_client.requests.Session.get")
    def test_404_returns_response_without_exit(self, mock_get):
        """404 エラーで SystemExit せず Response を返すことを検証する。"""
        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_response.reason = "Not Found"
        mock_get.return_value = mock_response

        client = HttpClient(token="test-token")
        result = client.get_response("http://example.com/api")

        assert result is mock_response
        assert result.status_code == 404

    @patch("pr2m_export.http_client.time.sleep")
    @patch("pr2m_export.http_client.requests.Session.get")
    def test_5xx_retries_then_exits(self, mock_get, mock_sleep):
        """5xx エラーでリトライ後に SystemExit することを検証する。"""
        mock_response = MagicMock()
        mock_response.status_code = 502
        mock_response.reason = "Bad Gateway"
        mock_get.return_value = mock_response

        client = HttpClient(token="test-token", max_retries=2)

        with pytest.raises(SystemExit):
            client.get_response("http://example.com/api")

        assert mock_get.call_count == 3

    @patch("pr2m_export.http_client.time.sleep")
    @patch("pr2m_export.http_client.requests.Session.get")
    def test_5xx_recovery_on_retry(self, mock_get, mock_sleep):
        """5xx 後のリトライで成功した場合 Response を返すことを検証する。"""
        mock_fail = MagicMock()
        mock_fail.status_code = 503
        mock_fail.reason = "Service Unavailable"

        mock_success = MagicMock()
        mock_success.status_code = 200
        mock_get.side_effect = [mock_fail, mock_success]

        client = HttpClient(token="test-token", max_retries=3)
        result = client.get_response("http://example.com/api")

        assert result is mock_success
        assert mock_get.call_count == 2

    @patch("pr2m_export.http_client.time.sleep")
    @patch("pr2m_export.http_client.requests.Session.get")
    def test_connection_error_retries_then_exits(
        self, mock_get, mock_sleep
    ):
        """接続エラーでリトライ後に SystemExit することを検証する。"""
        import requests as req

        mock_get.side_effect = req.ConnectionError("Connection refused")

        client = HttpClient(token="test-token", max_retries=2)

        with pytest.raises(SystemExit):
            client.get_response("http://example.com/api")

        assert mock_get.call_count == 3

    @patch("pr2m_export.http_client.time.sleep")
    @patch("pr2m_export.http_client.requests.Session.get")
    def test_connection_error_recovery_on_retry(
        self, mock_get, mock_sleep
    ):
        """接続エラー後のリトライで成功した場合 Response を返す。"""
        import requests as req

        mock_success = MagicMock()
        mock_success.status_code = 200

        mock_get.side_effect = [
            req.ConnectionError("Connection refused"),
            mock_success,
        ]

        client = HttpClient(token="test-token", max_retries=3)
        result = client.get_response("http://example.com/api")

        assert result is mock_success
        assert mock_get.call_count == 2

    @patch("pr2m_export.http_client.requests.Session.get")
    def test_headers_passed_to_session(self, mock_get):
        """headers パラメータがセッションに渡されることを検証する。"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_get.return_value = mock_response

        client = HttpClient(token="test-token")
        custom_headers = {"Accept": "application/vnd.github.diff"}
        client.get_response(
            "http://example.com/api", headers=custom_headers
        )

        mock_get.assert_called_once_with(
            "http://example.com/api",
            params=None,
            headers=custom_headers,
        )

    @patch("pr2m_export.http_client.requests.Session.get")
    def test_params_passed_to_session(self, mock_get):
        """params パラメータがセッションに渡されることを検証する。"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_get.return_value = mock_response

        client = HttpClient(token="test-token")
        client.get_response(
            "http://example.com/api",
            params={"per_page": 100},
        )

        mock_get.assert_called_once_with(
            "http://example.com/api",
            params={"per_page": 100},
            headers=None,
        )
