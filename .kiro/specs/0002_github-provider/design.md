# Design Document

## Introduction

本ドキュメントは PR2M_Export プロジェクトへの GitHub（github.com）プロバイダ追加の技術設計を定義する。GitHubProvider の実装、HttpClient のカスタムヘッダー対応拡張、CLI のプロバイダ選択ロジック更新を対象とする。

## Architecture Overview

```
┌─────────────────────────────────────────────────────┐
│                    cli.py                            │
│  (argparse, フロー制御, プロバイダ選択, 分割出力)       │
└────────┬───────────────┬───────────────┬────────────┘
         │               │               │
         ▼               ▼               ▼
┌────────────┐  ┌────────────────┐  ┌──────────────────┐
│  config.py │  │ providers/     │  │ markdown_writer.py│
│  (設定管理) │  │  base.py       │  │ (Markdown生成)    │
└────────────┘  │  bitbucket_dc  │  └──────────────────┘
                │  github ← NEW  │
                └───────┬────────┘
                        │
                        ▼
                ┌────────────────┐
                │ http_client.py │
                │ (HTTP通信)      │
                └────────────────┘
```

**変更対象モジュール:**

| モジュール | 変更種別 | 概要 |
|-----------|---------|------|
| `pr2m_export/providers/github.py` | 新規作成 | GitHubProvider 実装 |
| `pr2m_export/http_client.py` | 拡張 | get/get_text に headers パラメータ追加 |
| `pr2m_export/cli.py` | 修正 | `_select_provider` に GitHub 判定追加 |
| `pr2m_export/providers/__init__.py` | 修正 | GitHubProvider のエクスポート追加 |

**データフロー:**
1. CLI が `base_url` に "github.com" が含まれるかを判定し GitHubProvider を選択
2. GitHubProvider が HttpClient 経由で GitHub REST API v3 を呼び出し
3. ページネーションは Link ヘッダーの `rel="next"` で次ページを判定
4. Rate Limit (403 + X-RateLimit-Remaining=0) 検出時は Reset 時刻まで待機してリトライ
5. 差分取得は `Accept: application/vnd.github.diff` ヘッダーを付与して get_text を使用

## Components

### 1. providers/github.py — GitHub プロバイダ（新規）

**責務:** GitHub REST API v3 を使用した PR 情報取得

```python
"""GitHub プロバイダ。REST API v3 を使用してPR情報を取得する。"""

from __future__ import annotations

import re
import sys
import time
from typing import Any, Optional

from pr2m_export.http_client import HttpClient
from pr2m_export.providers.base import BaseProvider


class GitHubProvider(BaseProvider):
    """GitHub（github.com）用プロバイダ。

    GitHub REST API v3 を使用してPR情報を取得する。
    Link ヘッダーによるページネーション、Rate Limit 対応を含む。
    """

    # ステータスマッピング定数
    _STATE_MAP = {
        "merged": "closed",   # API には state=closed で問い合わせ、merged_at で判定
        "open": "open",
        "closed": "closed",   # API には state=closed で問い合わせ、merged_at==null で判定
    }

    def __init__(
        self,
        http_client: HttpClient,
        base_url: str,
        repo: str,
        state: str = "merged",
        pr_ids: Optional[list[int]] = None,
    ) -> None:
        """GitHubプロバイダを初期化する。

        Args:
            http_client: HTTP通信クライアント
            base_url: GitHub API ベースURL（例: https://api.github.com）
            repo: リポジトリパス（{owner}/{repo} 形式）
            state: 取得対象PRステータス（merged, open, closed）
            pr_ids: 取得対象PR番号リスト（省略時は全PR）

        Raises:
            SystemExit: repo が {owner}/{repo} 形式でない場合
        """
        self._http_client = http_client
        self._base_url = base_url.rstrip("/")
        self._repo = self._validate_repo(repo)
        self._state = state.lower()
        self._pr_ids = pr_ids

    def list_pull_requests(self) -> list[dict[str, Any]]:
        """PR一覧を取得する。ステータスフィルタとページネーションを処理する。"""
        ...

    def get_pull_request_detail(self, pr_id: int) -> dict[str, Any]:
        """特定PRの詳細情報を取得する。"""
        ...

    def get_comments(self, pr_id: int) -> list[dict[str, Any]]:
        """特定PRのコメント一覧を取得する（Issue Comments API使用）。"""
        ...

    def get_review_comments(self, pr_id: int) -> list[dict[str, Any]]:
        """特定PRのレビューコメント一覧を取得する。"""
        ...

    def get_diff(self, pr_id: int) -> str:
        """特定PRの差分情報を取得する（Accept: application/vnd.github.diff）。"""
        ...

    def _validate_repo(self, repo: str) -> str:
        """リポジトリパスを検証する。

        {owner}/{repo} 形式であることを確認する。
        不正な場合は「現象・原因・対処方法」形式のエラーで終了する。
        """
        ...

    def _paginate(self, url: str, params: Optional[dict] = None) -> list[dict]:
        """Link ヘッダーベースのページネーションで全データを取得する。

        Link ヘッダーの rel="next" URL で次ページを判定する。
        Rate Limit 検出時は自動待機・リトライする。
        """
        ...

    def _extract_pr_info(self, raw: dict[str, Any]) -> dict[str, Any]:
        """APIレスポンスからPR情報を抽出し、共通ステータス語彙に変換する。"""
        ...

    def _extract_comment(self, raw: dict[str, Any]) -> dict[str, Any]:
        """コメントレスポンスから正規化された辞書を生成する。"""
        ...

    def _extract_review_comment(self, raw: dict[str, Any]) -> dict[str, Any]:
        """レビューコメントレスポンスから正規化された辞書を生成する。"""
        ...

    def _map_status(self, state: str, merged_at: Optional[str]) -> str:
        """GitHub API の state/merged_at を共通ステータスに変換する。"""
        ...

    def _parse_link_header(self, link_header: str) -> Optional[str]:
        """Link ヘッダーから rel="next" の URL を抽出する。"""
        ...

    def _handle_rate_limit(self, response: requests.Response) -> None:
        """Rate Limit 検出時に待機する。待機メッセージを stderr に出力する。"""
        ...
```

**API エンドポイント:**

| 操作 | エンドポイント | メソッド |
|------|--------------|---------|
| PR一覧 | `GET /repos/{owner}/{repo}/pulls?state={state}&per_page=100` | get (JSON) |
| PR詳細 | `GET /repos/{owner}/{repo}/pulls/{pull_number}` | get (JSON) |
| PRコメント | `GET /repos/{owner}/{repo}/issues/{issue_number}/comments` | get (JSON) |
| レビューコメント | `GET /repos/{owner}/{repo}/pulls/{pull_number}/comments` | get (JSON) |
| PR差分 | `GET /repos/{owner}/{repo}/pulls/{pull_number}` + Accept ヘッダー | get_text |

**ステータスマッピングロジック:**

```python
def _map_status(self, state: str, merged_at: Optional[str]) -> str:
    """GitHub API の state/merged_at を共通ステータスに変換する。

    Args:
        state: GitHub API の state フィールド ("open" or "closed")
        merged_at: マージ日時（null の場合はマージされていない）

    Returns:
        共通ステータス語彙 ("open", "merged", "closed")
    """
    if state == "open":
        return "open"
    # state == "closed" の場合
    if merged_at is not None:
        return "merged"
    return "closed"
```

**ページネーション処理:**

```python
def _paginate(self, url: str, params: Optional[dict] = None) -> list[dict]:
    """Link ヘッダーベースのページネーション。

    GitHub API は Link ヘッダーで次ページURLを提供する。
    形式: <https://api.github.com/...?page=2>; rel="next"
    """
    all_items: list[dict] = []
    request_params = dict(params) if params else {}
    request_params.setdefault("per_page", 100)
    next_url: Optional[str] = url

    while next_url:
        response = self._http_client.get_response(next_url, params=request_params)
        # Rate Limit チェック
        if response.status_code == 403:
            if response.headers.get("X-RateLimit-Remaining") == "0":
                self._handle_rate_limit(response)
                continue  # リトライ
        items = response.json()
        all_items.extend(items)

        # Link ヘッダーから次ページURL抽出
        link_header = response.headers.get("Link", "")
        next_url = self._parse_link_header(link_header)
        request_params = {}  # 次ページURLにはパラメータが含まれている

    return all_items
```

**Link ヘッダーパース:**

```python
def _parse_link_header(self, link_header: str) -> Optional[str]:
    """Link ヘッダーから rel="next" の URL を抽出する。

    Args:
        link_header: Link ヘッダー値
            例: '<https://api.github.com/repos/o/r/pulls?page=2>; rel="next"'

    Returns:
        次ページURL。存在しない場合は None
    """
    if not link_header:
        return None
    # rel="next" を含むリンクを抽出
    match = re.search(r'<([^>]+)>;\s*rel="next"', link_header)
    return match.group(1) if match else None
```

**Rate Limit 対応:**

```python
def _handle_rate_limit(self, response: requests.Response) -> None:
    """Rate Limit 検出時に待機する。

    X-RateLimit-Reset ヘッダーの UNIX タイムスタンプまで待機し、
    待機開始メッセージを stderr に出力する。
    """
    reset_timestamp = int(response.headers.get("X-RateLimit-Reset", "0"))
    wait_seconds = max(0, reset_timestamp - int(time.time())) + 1
    print(
        f"[情報] GitHub API Rate Limit に到達しました。"
        f"{wait_seconds}秒間待機します...",
        file=sys.stderr,
    )
    time.sleep(wait_seconds)
```

**リポジトリパスバリデーション:**

```python
def _validate_repo(self, repo: str) -> str:
    """リポジトリパスを検証する。

    {owner}/{repo} 形式（スラッシュで区切られた2つの非空文字列）であることを確認する。
    """
    repo = repo.strip("/")
    parts = repo.split("/")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        print(
            "[エラー] リポジトリパスの形式が不正です\n"
            "  現象: リポジトリパスの形式が不正です\n"
            f"  原因: {owner}/{repo} 形式で指定する必要があります（入力値: {repo}）\n"
            "  対処: --repo オプションの値を owner/repo 形式に修正してください",
            file=sys.stderr,
        )
        raise SystemExit(1)
    return repo
```

### 2. http_client.py — カスタムヘッダー対応拡張

**責務:** 既存の get/get_text メソッドにオプション headers パラメータを追加

**変更内容:**

```python
def get(
    self, url: str, params: Optional[dict] = None, headers: Optional[dict] = None
) -> dict:
    """HTTP GETリクエストを送信し、JSONレスポンスを返す。

    Args:
        url: リクエスト先URL
        params: クエリパラメータ
        headers: 追加HTTPヘッダー（セッションヘッダーにマージ）

    Returns:
        JSONレスポンスをdictとして返す
    """
    for attempt in range(self._max_retries + 1):
        try:
            response = self._session.get(url, params=params, headers=headers)
        except (requests.ConnectionError, requests.Timeout) as exc:
            # ... 既存リトライロジック ...
            ...
        # ... 既存エラー処理 ...
        return response.json()


def get_text(
    self, url: str, params: Optional[dict] = None, headers: Optional[dict] = None
) -> str:
    """HTTP GETリクエストを送信し、テキストレスポンスを返す。

    Args:
        url: リクエスト先URL
        params: クエリパラメータ
        headers: 追加HTTPヘッダー（セッションヘッダーにマージ）

    Returns:
        レスポンスボディをテキストとして返す
    """
    for attempt in range(self._max_retries + 1):
        try:
            response = self._session.get(url, params=params, headers=headers)
        except (requests.ConnectionError, requests.Timeout) as exc:
            # ... 既存リトライロジック ...
            ...
        # ... 既存エラー処理 ...
        return response.text
```

**追加メソッド（Rate Limit対応用）:**

```python
def get_response(
    self, url: str, params: Optional[dict] = None, headers: Optional[dict] = None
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
    """
    ...
```

**後方互換性:**
- `headers` パラメータはオプション（デフォルト None）
- None の場合は `requests.Session.get()` に headers=None を渡す（既存動作と同一）
- 既存テストは変更なしでパスする

### 3. cli.py — プロバイダ選択ロジック更新

**変更内容:** `_select_provider` に GitHub 判定を追加

```python
from pr2m_export.providers.github import GitHubProvider


def _select_provider(config: Dict[str, Any], http_client: HttpClient) -> BaseProvider:
    """base_url に基づいて適切なプロバイダを選択・生成する。

    Args:
        config: マージ済み設定辞書
        http_client: HTTP通信クライアント

    Returns:
        選択されたプロバイダインスタンス
    """
    base_url = config["base_url"]

    if "github.com" in base_url:
        return GitHubProvider(
            http_client=http_client,
            base_url="https://api.github.com",
            repo=config["repo"],
            state=config.get("state", "merged"),
            pr_ids=config.get("pr_ids"),
        )

    # デフォルト: Bitbucket DC
    return BitbucketDCProvider(
        http_client=http_client,
        base_url=config["base_url"],
        repo=config["repo"],
        state=config.get("state", "MERGED"),
        pr_ids=config.get("pr_ids"),
    )
```

## Data Models

### GitHubProvider が返すデータ構造

```python
# PR情報（list_pull_requests / get_pull_request_detail が返す辞書）
GitHubPRData = {
    "id": int,                    # PR番号（number フィールド）
    "title": str,                 # PRタイトル
    "description": str,           # PR説明（body フィールド、null → ""）
    "state": str,                 # 共通ステータス（"open", "merged", "closed"）
    "author": str,                # 作成者（user.login）
    "created_date": str,          # 作成日（created_at、ISO 8601形式）
}

# コメント情報（get_comments が返す辞書）
GitHubCommentData = {
    "author": str,                # コメント投稿者（user.login）
    "text": str,                  # コメント本文（body）
    "created_date": str,          # 投稿日（created_at）
}

# レビューコメント情報（get_review_comments が返す辞書）
GitHubReviewCommentData = {
    "author": str,                # コメント投稿者（user.login）
    "text": str,                  # コメント本文（body）
    "file_path": str,             # 対象ファイルパス（path）
    "line": int,                  # 対象行番号（line ?? original_line ?? 0）
    "created_date": str,          # 投稿日（created_at）
}
```

### GitHub API レスポンス → 内部データ変換マッピング

| GitHub API フィールド | 内部フィールド | 変換ルール |
|---------------------|-------------|-----------|
| `number` | `id` | そのまま |
| `title` | `title` | そのまま |
| `body` | `description` | null → 空文字列 |
| `state` + `merged_at` | `state` | _map_status で変換 |
| `user.login` | `author` | ネスト展開 |
| `created_at` | `created_date` | そのまま（ISO 8601） |
| `path` | `file_path` | そのまま |
| `line` / `original_line` | `line` | line 優先、なければ original_line、両方なし → 0 |

## Error Handling

### Rate Limit 対応

```
┌─────────┐    403 + X-RateLimit-Remaining=0    ┌──────────────┐
│ Request │ ─────────────────────────────────── │ 待機ループ    │
│         │                                     │ (Reset時刻    │
│         │ ◄─────── リトライ ────────────────── │  まで sleep)  │
└─────────┘                                     └──────────────┘
```

| 条件 | 動作 |
|------|------|
| 403 + X-RateLimit-Remaining == "0" | Reset 時刻まで待機 → リトライ |
| 403 + X-RateLimit-Remaining != "0" | 通常の 4xx エラー処理（即終了） |
| 5xx | 既存の指数バックオフリトライ |
| 接続エラー | 既存の指数バックオフリトライ |

### エラーメッセージ一覧

| 状況 | 現象 | 原因 | 対処 |
|------|------|------|------|
| repo 形式不正 | リポジトリパスの形式が不正です | {owner}/{repo} 形式で指定する必要があります | --repo オプションの値を owner/repo 形式に修正してください |
| Rate Limit 待機 | [情報] GitHub API Rate Limit に到達しました | （待機メッセージ、エラーではない） | 自動待機後にリトライ |
| API 4xx エラー | {status_code} {reason} - {url} | （HttpClient 既存処理に委譲） | （HttpClient 既存処理に委譲） |

## Edge Cases

### GitHubProvider

- `body` が null → 空文字列 `""` として `description` に設定
- `line` と `original_line` が両方 null → `line` フィールドは `0` を設定
- `merged_at` が null でない "closed" PR → "merged" ステータスとして扱う
- レスポンスが空リスト `[]` → 空リストとして返却（PR0件は正常）
- `per_page=100` を超えるPR数 → Link ヘッダーで自動ページネーション
- Rate Limit 中に再度 403 → 再度待機（ループで処理）
- repo パスの前後にスラッシュ → strip して正規化
- `user` フィールドが null（削除済みユーザー） → `author` は空文字列

### HttpClient 拡張

- `headers=None`（デフォルト）→ `requests.Session.get(headers=None)` と同等（既存動作維持）
- カスタムヘッダーがセッションヘッダーと重複するキーを持つ → requests の仕様により、リクエスト単位のヘッダーが優先される
- `get_response` で 4xx → Response オブジェクトをそのまま返却（呼び出し元で処理）

### CLI プロバイダ選択

- `base_url` が `https://github.com/owner/repo` 形式 → "github.com" を含むので GitHubProvider
- `base_url` が `https://github.example.com` → "github.com" を含まないので BitbucketDCProvider
- `base_url` が `https://api.github.com` → "github.com" を含むので GitHubProvider

## Testing Strategy

### テスト方針

- **単体テスト**: GitHubProvider の各メソッドを HttpClient モック付きでテスト
- **プロパティテスト**: ステータスマッピング、ページネーション、データ抽出をランダム入力で検証
- **後方互換テスト**: HttpClient の既存テストがパスすることを確認

### テストファイル構成

| ファイル | テスト対象 |
|---------|-----------|
| `tests/test_providers/test_github.py` | GitHubProvider の全メソッド |
| `tests/test_http_client.py` | HttpClient の headers パラメータ追加分 |
| `tests/test_cli.py` | プロバイダ選択ロジック |

### テスト対象と観点

| メソッド | 単体テスト | プロパティテスト |
|---------|-----------|----------------|
| `_map_status` | 全パターン網羅 | ランダム state/merged_at でマッピング検証 |
| `_paginate` | 1/2/3ページ | N ページでの全件取得 |
| `_extract_pr_info` | 正常・欠損フィールド | 全必須フィールド存在検証 |
| `_extract_comment` | 正常ケース | 全フィールド存在検証 |
| `_extract_review_comment` | line/original_line フォールバック | 全フィールド存在検証 |
| `_validate_repo` | 正常・不正形式 | 不正形式でのエラー発生 |
| `_parse_link_header` | 正常・空・不正 | — |
| `_handle_rate_limit` | モック time.sleep | — |
| `get` / `get_text` (headers) | ヘッダー付与検証 | ランダムヘッダーの伝達検証 |
| `_select_provider` | github.com 判定 | ランダムURL での判定正確性 |

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: ステータスマッピングの正確性

*For any* GitHub API レスポンスの state フィールド（"open" または "closed"）と merged_at フィールド（null または非null文字列）の組合せに対して、`_map_status` は以下の共通ステータスを返す: state=="open" → "open"、state=="closed" かつ merged_at!=null → "merged"、state=="closed" かつ merged_at==null → "closed"

**Validates: Requirements 1.1, 1.3, 2.3**

### Property 2: ページネーションによる全件取得

*For any* N ページ（N >= 1）に分割された GitHub API レスポンスにおいて、Link ヘッダーに rel="next" が含まれる限り次ページを取得し続け、最終的に返されるリストの要素数は全ページの要素数の合計と等しい

**Validates: Requirements 1.4, 3.3, 4.3**

### Property 3: PR詳細抽出の完全性

*For any* 有効な GitHub PR API レスポンス辞書に対して、`_extract_pr_info` の返却辞書は必ず id (int)、title (str)、description (str)、state (str)、author (str)、created_date (str) の全キーを含む

**Validates: Requirements 2.2**

### Property 4: コメント抽出の完全性

*For any* 有効な GitHub Issue Comment API レスポンス辞書に対して、`_extract_comment` の返却辞書は必ず author (str)、text (str)、created_date (str) の全キーを含む

**Validates: Requirements 3.2**

### Property 5: レビューコメント抽出と行番号フォールバック

*For any* 有効な GitHub Review Comment API レスポンス辞書に対して、`_extract_review_comment` の返却辞書は必ず author (str)、text (str)、file_path (str)、line (int)、created_date (str) の全キーを含み、line の値は元レスポンスの `line` フィールド（存在する場合）、なければ `original_line`、両方存在しない場合は 0 となる

**Validates: Requirements 4.2**

### Property 6: カスタムヘッダーのリクエスト反映

*For any* 非空のヘッダー辞書 H を HttpClient の get または get_text に渡した場合、実際に送信される HTTP リクエストには H のすべてのキー・値ペアが含まれる

**Validates: Requirements 6.1, 6.2**

### Property 7: プロバイダ選択の正確性

*For any* base_url 文字列に対して、"github.com" を部分文字列として含む場合かつその場合に限り GitHubProvider が選択され、含まない場合は BitbucketDCProvider が選択される

**Validates: Requirements 8.1, 8.2**

### Property 8: 有効なリポジトリパスの URL 構築

*For any* `{owner}/{repo}` 形式の有効なリポジトリパス（スラッシュで区切られた2つの非空文字列）に対して、GitHubProvider は正しいエンドポイント URL（`/repos/{owner}/{repo}/pulls/...`）を構築する

**Validates: Requirements 9.1**

### Property 9: 不正なリポジトリパスの拒否

*For any* `{owner}/{repo}` 形式でない文字列（スラッシュを含まない、3つ以上のセグメント、空セグメントを含む）に対して、GitHubProvider の初期化は SystemExit を発生させる

**Validates: Requirements 9.2**

### Property 10: 指定PR IDの完全取得

*For any* 非空の PR ID リスト L に対して、`list_pull_requests` の返却リストは L に含まれる全 ID の PR 情報を含み、返却リストの長さは L の長さと等しい

**Validates: Requirements 1.5**
