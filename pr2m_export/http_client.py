"""HTTP通信モジュール。プロキシ対応・リトライ機構を提供する。"""

import sys
import time
from typing import Optional

import requests


class HttpClient:
    """HTTP通信を担当するクライアントクラス。

    Bearer認証、プロキシ対応、指数バックオフリトライを提供する。
    """

    def __init__(
        self,
        token: str,
        proxy: Optional[str] = None,
        max_retries: int = 3,
    ) -> None:
        """HTTPクライアントを初期化する。

        Args:
            token: Bearer認証トークン
            proxy: プロキシURL（省略時はプロキシなし）
            max_retries: 最大リトライ回数（デフォルト3）
        """
        self._max_retries = max_retries
        self._session = requests.Session()
        self._session.headers.update({"Authorization": f"Bearer {token}"})

        if proxy:
            self._session.proxies = {"http": proxy, "https": proxy}

    def get(
        self,
        url: str,
        params: Optional[dict] = None,
        headers: Optional[dict] = None,
    ) -> dict:
        """HTTP GETリクエストを送信し、JSONレスポンスを返す。

        5xx・接続エラー時は指数バックオフでリトライする。
        4xx時はリトライせずエラーを報告する。

        Args:
            url: リクエスト先URL
            params: クエリパラメータ
            headers: 追加HTTPヘッダー（セッションヘッダーにマージ）

        Returns:
            JSONレスポンスをdictとして返す

        Raises:
            SystemExit: リトライ上限到達時またはリトライ不可エラー時
        """
        for attempt in range(self._max_retries + 1):
            try:
                response = self._session.get(
                    url, params=params, headers=headers
                )
            except (requests.ConnectionError, requests.Timeout) as exc:
                if attempt < self._max_retries:
                    delay = 2**attempt
                    time.sleep(delay)
                    continue
                self._exit_with_error(
                    phenomenon=f"接続エラー - {url}",
                    cause=f"サーバーへの接続に失敗しました: {exc}",
                    remediation="ネットワーク接続・プロキシ設定・サーバーの稼働状況を確認してください",
                )

            # 4xx エラー: リトライなしで即座にエラー報告
            if 400 <= response.status_code < 500:
                self._exit_with_error(
                    phenomenon=f"{response.status_code} {response.reason} - {url}",
                    cause=self._get_4xx_cause(response.status_code),
                    remediation=self._get_4xx_remediation(response.status_code),
                )

            # 5xx エラー: 指数バックオフでリトライ
            if 500 <= response.status_code < 600:
                if attempt < self._max_retries:
                    delay = 2**attempt
                    time.sleep(delay)
                    continue
                self._exit_with_error(
                    phenomenon=f"{response.status_code} {response.reason} - {url}",
                    cause="サーバー側で内部エラーが発生しています",
                    remediation="しばらく時間をおいて再実行するか、サーバー管理者に問い合わせてください",
                )

            # 正常レスポンス
            return response.json()

        # ここには到達しないが、型チェッカー対策
        self._exit_with_error(  # pragma: no cover
            phenomenon=f"予期しないエラー - {url}",
            cause="リトライ処理で予期しない状態が発生しました",
            remediation="開発者に問い合わせてください",
        )

    def _exit_with_error(
        self, phenomenon: str, cause: str, remediation: str
    ) -> None:
        """エラーメッセージを標準エラー出力に表示してプログラムを終了する。

        Args:
            phenomenon: 現象の説明
            cause: 原因の説明
            remediation: 対処方法
        """
        message = (
            "[エラー] HTTP通信に失敗しました\n"
            f"  現象: {phenomenon}\n"
            f"  原因: {cause}\n"
            f"  対処: {remediation}"
        )
        print(message, file=sys.stderr)
        raise SystemExit(1)

    def get_text(
        self,
        url: str,
        params: Optional[dict] = None,
        headers: Optional[dict] = None,
    ) -> str:
        """HTTP GETリクエストを送信し、テキストレスポンスを返す。

        5xx・接続エラー時は指数バックオフでリトライする。
        4xx時はリトライせずエラーを報告する。

        Args:
            url: リクエスト先URL
            params: クエリパラメータ
            headers: 追加HTTPヘッダー（セッションヘッダーにマージ）

        Returns:
            レスポンスボディをテキストとして返す

        Raises:
            SystemExit: リトライ上限到達時またはリトライ不可エラー時
        """
        for attempt in range(self._max_retries + 1):
            try:
                response = self._session.get(
                    url, params=params, headers=headers
                )
            except (requests.ConnectionError, requests.Timeout) as exc:
                if attempt < self._max_retries:
                    delay = 2**attempt
                    time.sleep(delay)
                    continue
                self._exit_with_error(
                    phenomenon=f"接続エラー - {url}",
                    cause=f"サーバーへの接続に失敗しました: {exc}",
                    remediation="ネットワーク接続・プロキシ設定・サーバーの稼働状況を確認してください",
                )

            # 4xx エラー: リトライなしで即座にエラー報告
            if 400 <= response.status_code < 500:
                self._exit_with_error(
                    phenomenon=f"{response.status_code} {response.reason} - {url}",
                    cause=self._get_4xx_cause(response.status_code),
                    remediation=self._get_4xx_remediation(response.status_code),
                )

            # 5xx エラー: 指数バックオフでリトライ
            if 500 <= response.status_code < 600:
                if attempt < self._max_retries:
                    delay = 2**attempt
                    time.sleep(delay)
                    continue
                self._exit_with_error(
                    phenomenon=f"{response.status_code} {response.reason} - {url}",
                    cause="サーバー側で内部エラーが発生しています",
                    remediation="しばらく時間をおいて再実行するか、サーバー管理者に問い合わせてください",
                )

            # 正常レスポンス
            return response.text

        # ここには到達しないが、型チェッカー対策
        self._exit_with_error(  # pragma: no cover
            phenomenon=f"予期しないエラー - {url}",
            cause="リトライ処理で予期しない状態が発生しました",
            remediation="開発者に問い合わせてください",
        )

    def get_response(
        self,
        url: str,
        params: Optional[dict] = None,
        headers: Optional[dict] = None,
    ) -> requests.Response:
        """HTTP GETリクエストを送信し、Responseオブジェクトを返す。

        GitHubProvider がレスポンスヘッダー（Link, X-RateLimit-*）を
        直接参照するために使用する。5xx/接続エラーのリトライは実行するが、
        4xx は呼び出し元に判断を委ねるため Response をそのまま返す。

        Args:
            url: リクエスト先URL
            params: クエリパラメータ
            headers: 追加HTTPヘッダー

        Returns:
            requests.Response オブジェクト

        Raises:
            SystemExit: リトライ上限到達時（5xx/接続エラー）
        """
        for attempt in range(self._max_retries + 1):
            try:
                response = self._session.get(
                    url, params=params, headers=headers
                )
            except (requests.ConnectionError, requests.Timeout) as exc:
                if attempt < self._max_retries:
                    delay = 2**attempt
                    time.sleep(delay)
                    continue
                self._exit_with_error(
                    phenomenon=f"接続エラー - {url}",
                    cause=f"サーバーへの接続に失敗しました: {exc}",
                    remediation=(
                        "ネットワーク接続・プロキシ設定・"
                        "サーバーの稼働状況を確認してください"
                    ),
                )

            # 4xx: 呼び出し元に判断を委ねる（Rate Limit等）
            if 400 <= response.status_code < 500:
                return response

            # 5xx エラー: 指数バックオフでリトライ
            if 500 <= response.status_code < 600:
                if attempt < self._max_retries:
                    delay = 2**attempt
                    time.sleep(delay)
                    continue
                self._exit_with_error(
                    phenomenon=(
                        f"{response.status_code}"
                        f" {response.reason} - {url}"
                    ),
                    cause="サーバー側で内部エラーが発生しています",
                    remediation=(
                        "しばらく時間をおいて再実行するか、"
                        "サーバー管理者に問い合わせてください"
                    ),
                )

            # 正常レスポンス（2xx/3xx）
            return response

        # ここには到達しないが、型チェッカー対策
        self._exit_with_error(  # pragma: no cover
            phenomenon=f"予期しないエラー - {url}",
            cause="リトライ処理で予期しない状態が発生しました",
            remediation="開発者に問い合わせてください",
        )

    def _get_4xx_cause(self, status_code: int) -> str:
        """4xxステータスコードに対応する原因メッセージを返す。

        Args:
            status_code: HTTPステータスコード

        Returns:
            原因を説明する文字列
        """
        causes = {
            400: "リクエストの形式が不正です",
            401: "認証トークンが無効または期限切れです",
            403: "リソースへのアクセス権限がありません",
            404: "指定されたリソースが見つかりません",
        }
        return causes.get(status_code, "クライアントエラーが発生しました")

    def _get_4xx_remediation(self, status_code: int) -> str:
        """4xxステータスコードに対応する対処方法を返す。

        Args:
            status_code: HTTPステータスコード

        Returns:
            対処方法を説明する文字列
        """
        remediations = {
            400: "リクエストパラメータ（URL、リポジトリパス等）を確認してください",
            401: "トークンを再生成して --token オプションまたは設定ファイルで指定してください",
            403: "トークンの権限設定を確認してください",
            404: "base-url とリポジトリパスが正しいか確認してください",
        }
        return remediations.get(
            status_code, "リクエスト内容を確認して再実行してください"
        )
