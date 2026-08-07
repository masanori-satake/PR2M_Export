# Design Document

## Introduction

本ドキュメントは PR2M_Export プロジェクトの基盤モジュールと Bitbucket Data Center プロバイダの技術設計を定義する。HTTP通信、設定管理、プロバイダ抽象化、Bitbucket DC PR取得、Markdown生成・出力、CLIエントリポイントの6モジュールを対象とする。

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
                └───────┬────────┘
                        │
                        ▼
                ┌────────────────┐
                │ http_client.py │
                │ (HTTP通信)      │
                └────────────────┘
```

データフロー:
1. CLI が argparse で引数を解析
2. config.py が YAML + CLI引数 + デフォルトをマージ
3. CLI が base-url に基づきプロバイダを選択・生成
4. プロバイダが http_client 経由で API を呼び出し PR 情報を取得
5. CLI が取得した PR 情報を markdown_writer に渡す
6. markdown_writer がサイズ制限に従いファイルを生成

## Components

### 1. http_client.py — HTTP通信モジュール

**責務:** requests ベースの HTTP GET 通信、プロキシ対応、Bearer 認証、指数バックオフリトライ

```python
"""HTTP通信モジュール。プロキシ対応・リトライ機構を提供する。"""

import time
import sys
from typing import Optional

import requests


class HttpClient:
    """HTTP通信を担当するクライアントクラス。"""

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
        ...

    def get(self, url: str, params: Optional[dict] = None) -> dict:
        """HTTP GETリクエストを送信し、JSONレスポンスを返す。

        5xx・接続エラー時は指数バックオフでリトライする。
        4xx時はリトライせずエラーを報告する。

        Args:
            url: リクエスト先URL
            params: クエリパラメータ

        Returns:
            JSONレスポンスをdictとして返す

        Raises:
            SystemExit: リトライ上限到達時またはリトライ不可エラー時
        """
        ...
```

**リトライ戦略:**
- 対象: 5xx ステータスコード（500〜599）、接続エラー（`ConnectionError`, `Timeout`）
- 間隔: 指数バックオフ（1秒、2秒、4秒、...）— `delay = 2 ** attempt` 秒
- 上限: `max_retries` 回（デフォルト3回、設定ファイルで変更可能）
- 4xx: リトライなし、即座にエラー報告

**エラーメッセージ形式:**
```
[エラー] HTTP通信に失敗しました
  現象: {status_code} {reason} - {url}
  原因: {原因の説明}
  対処: {対処方法}
```

### 2. config.py — 設定管理モジュール

**責務:** YAML設定ファイルの読み込み、CLI引数とのマージ、バリデーション

```python
"""設定管理モジュール。YAML設定ファイルとCLI引数をマージする。"""

from pathlib import Path
from typing import Any, Optional

import yaml


# デフォルト設定値
DEFAULTS: dict[str, Any] = {
    "output_dir": "output",
    "max_retries": 3,
    "state": "MERGED",
}

# 必須項目
REQUIRED_KEYS: list[str] = ["base_url", "token", "repo"]


def load_config(
    cli_args: dict[str, Any],
    config_path: Optional[str] = None,
) -> dict[str, Any]:
    """設定ファイルとCLI引数をマージした設定を返す。

    優先順位: CLI引数 > 設定ファイル > デフォルト

    Args:
        cli_args: argparse で解析されたCLI引数（Noneの項目は未指定とみなす）
        config_path: --config で指定されたパス（省略時はCWD検索）

    Returns:
        マージ済み設定辞書

    Raises:
        SystemExit: YAML構文エラーまたは必須項目不足時
    """
    ...


def _find_config_file(config_path: Optional[str]) -> Optional[Path]:
    """設定ファイルのパスを解決する。

    検索順: --config 指定パス → カレントディレクトリの pr2m_config.yaml
    """
    ...


def _validate_required(config: dict[str, Any]) -> None:
    """必須項目の存在を検証する。不足時は SystemExit を送出する。"""
    ...
```

**設定ファイル形式 (pr2m_config.yaml):**
```yaml
base_url: "https://bitbucket.example.com/rest/api/1.0"
token: "your-access-token"
repo: "projects/PROJ/repos/my-repo"
output_dir: "output"
max_mb: 10
stop_threshold_mb: 50
proxy: "http://proxy.example.com:8080"
max_retries: 3
state: "MERGED"
```

### 3. providers/base.py — プロバイダ基底クラス

**責務:** 全プロバイダ共通のインターフェース定義

```python
"""プロバイダ基底クラス。全Gitサービスプロバイダ共通のインターフェースを定義する。"""

from abc import ABC, abstractmethod
from typing import Any


class BaseProvider(ABC):
    """Gitサービスプロバイダの抽象基底クラス。"""

    @abstractmethod
    def list_pull_requests(self) -> list[dict[str, Any]]:
        """PR一覧を取得する。

        Returns:
            PR情報の辞書リスト
        """
        ...

    @abstractmethod
    def get_pull_request_detail(self, pr_id: int) -> dict[str, Any]:
        """特定PRの詳細情報を取得する。

        Args:
            pr_id: PR番号

        Returns:
            タイトル、説明、ステータス、作成者を含む辞書
        """
        ...

    @abstractmethod
    def get_comments(self, pr_id: int) -> list[dict[str, Any]]:
        """特定PRのコメント一覧を取得する。

        Args:
            pr_id: PR番号

        Returns:
            コメント情報の辞書リスト
        """
        ...

    @abstractmethod
    def get_review_comments(self, pr_id: int) -> list[dict[str, Any]]:
        """特定PRのレビューコメント一覧を取得する。

        Args:
            pr_id: PR番号

        Returns:
            レビューコメント情報の辞書リスト
        """
        ...

    @abstractmethod
    def get_diff(self, pr_id: int) -> str:
        """特定PRの差分情報を取得する。

        Args:
            pr_id: PR番号

        Returns:
            差分情報の文字列
        """
        ...
```

### 4. providers/bitbucket_dc.py — Bitbucket Data Center プロバイダ

**責務:** Bitbucket DC REST API v1 を使用した PR 情報取得

```python
"""Bitbucket Data Center プロバイダ。REST API v1 を使用してPR情報を取得する。"""

from typing import Any, Optional

from pr2m_export.http_client import HttpClient
from pr2m_export.providers.base import BaseProvider


class BitbucketDCProvider(BaseProvider):
    """Bitbucket Data Center 用プロバイダ。"""

    def __init__(
        self,
        http_client: HttpClient,
        base_url: str,
        repo: str,
        state: str = "MERGED",
        pr_ids: Optional[list[int]] = None,
    ) -> None:
        """Bitbucket DCプロバイダを初期化する。

        Args:
            http_client: HTTP通信クライアント
            base_url: Bitbucket DC ベースURL
            repo: リポジトリパス（projects/{key}/repos/{slug} 形式）
            state: 取得対象PRステータス（デフォルト: MERGED）
            pr_ids: 取得対象PR番号リスト（省略時は全PR）
        """
        ...

    def list_pull_requests(self) -> list[dict[str, Any]]:
        """PR一覧を取得する。ページネーションを自動処理する。"""
        ...

    def get_pull_request_detail(self, pr_id: int) -> dict[str, Any]:
        """特定PRの詳細情報を取得する。"""
        ...

    def get_comments(self, pr_id: int) -> list[dict[str, Any]]:
        """特定PRのコメント一覧を取得する（activitiesエンドポイント使用）。"""
        ...

    def get_review_comments(self, pr_id: int) -> list[dict[str, Any]]:
        """特定PRのレビューコメント一覧を取得する。"""
        ...

    def get_diff(self, pr_id: int) -> str:
        """特定PRの差分情報を取得する。"""
        ...

    def _paginate(self, url: str, params: Optional[dict] = None) -> list[dict]:
        """ページネーションを処理して全データを取得する。

        isLastPage フィールドで終端判定、start パラメータで次ページを要求する。
        """
        ...

    def _normalize_repo_path(self, repo: str) -> str:
        """リポジトリパスを正規化する。

        '{projectKey}/{repoSlug}' → 'projects/{projectKey}/repos/{repoSlug}'
        """
        ...
```

**API エンドポイント:**
| 操作 | エンドポイント |
|------|--------------|
| PR一覧 | `GET {base_url}/projects/{key}/repos/{slug}/pull-requests?state={state}` |
| PR詳細 | `GET {base_url}/projects/{key}/repos/{slug}/pull-requests/{prId}` |
| PRコメント | `GET {base_url}/projects/{key}/repos/{slug}/pull-requests/{prId}/activities` |
| PR差分 | `GET {base_url}/projects/{key}/repos/{slug}/pull-requests/{prId}/diff` |

**ページネーション処理:**
```python
# レスポンス構造
{
    "values": [...],       # データ配列
    "isLastPage": false,   # 最終ページフラグ
    "nextPageStart": 25    # 次ページの start 値
}
```

### 5. markdown_writer.py — Markdown生成・出力モジュール

**責務:** PR情報から Markdown 文字列を生成し、サイズ制限に従ってファイルに書き出す

```python
"""Markdown生成・出力モジュール。PR情報をMarkdownファイルとして書き出す。"""

import os
from datetime import datetime
from pathlib import Path
from typing import Any, Optional


class MarkdownWriter:
    """PR情報からMarkdownを生成しファイルに書き出すクラス。"""

    def __init__(
        self,
        output_dir: str = "output",
        max_mb: Optional[float] = None,
        stop_threshold_mb: Optional[float] = None,
        overwrite: bool = False,
    ) -> None:
        """MarkdownWriterを初期化する。

        Args:
            output_dir: 出力先ディレクトリ
            max_mb: 1ファイルあたりの最大サイズ（MB）
            stop_threshold_mb: 実行全体の累計出力上限（MB）
            overwrite: 既存ファイル上書きフラグ
        """
        ...

    def write(self, repo_name: str, pull_requests: list[dict[str, Any]]) -> list[str]:
        """PR情報をMarkdownファイルとして出力する。

        Args:
            repo_name: リポジトリ名（ファイル名に使用）
            pull_requests: PR情報辞書のリスト

        Returns:
            出力されたファイルパスのリスト
        """
        ...

    def _format_pr(self, pr: dict[str, Any]) -> str:
        """単一PRのMarkdown文字列を生成する。"""
        ...

    def _resolve_filename(self, base_name: str, index: int) -> Path:
        """出力ファイル名を解決する。

        分割時はインデックス付与、既存ファイルがある場合はSuffix付与。
        """
        ...

    def _generate_suffix(self) -> str:
        """タイムスタンプ Suffix を生成する（形式: _YYMMDD_HHMMSS）。"""
        ...
```

**ファイル命名規則:**
| 状況 | ファイル名 |
|------|-----------|
| 通常（1ファイル） | `{repo_name}_PRs.md` |
| 分割時（2番目以降） | `{repo_name}_PRs_2.md`, `{repo_name}_PRs_3.md` |
| 上書き禁止+既存あり | `{repo_name}_PRs_260503_160502.md` |
| 分割+上書き禁止+既存あり | `{repo_name}_PRs_260503_160502.md`, `{repo_name}_PRs_260503_160502_2.md` |

**Markdown 出力形式:**
```markdown
# {リポジトリ名} Pull Requests

---

## PR #{pr_id}: {title}

- **ステータス:** {state}
- **作成者:** {author}
- **作成日:** {created_date}

### 説明

{description}

### コメント

#### {author} ({date})

{comment_text}

### レビューコメント

#### {file_path}:{line} - {author} ({date})

{review_comment_text}

### 差分

```diff
{diff_content}
```

---
```

### 6. cli.py — CLIエントリポイント

**責務:** 引数解析、設定読み込み、プロバイダ選択、取得〜出力の全体フロー制御

```python
"""CLIエントリポイント。PR情報取得からMarkdown出力までのフロー制御を担当する。"""

import argparse
import sys
from typing import NoReturn

from pr2m_export.config import load_config
from pr2m_export.http_client import HttpClient
from pr2m_export.markdown_writer import MarkdownWriter
from pr2m_export.providers.base import BaseProvider
from pr2m_export.providers.bitbucket_dc import BitbucketDCProvider


def main() -> None:
    """CLIのメインエントリポイント。"""
    ...


def _parse_args() -> argparse.Namespace:
    """コマンドライン引数を解析する。"""
    ...


def _select_provider(config: dict, http_client: HttpClient) -> BaseProvider:
    """base_url に基づいて適切なプロバイダを選択・生成する。

    初期リリースでは Bitbucket DC のみサポート。
    将来的に GitHub, GitHub Enterprise を追加予定。
    """
    ...


def _error_exit(message: str) -> NoReturn:
    """エラーメッセージを標準エラー出力に表示して終了コード1で終了する。"""
    ...


if __name__ == "__main__":
    main()
```

**CLI 引数一覧:**
| 引数 | 型 | デフォルト | 説明 |
|------|-----|-----------|------|
| `--config` | str | None | 設定ファイルパス |
| `--base-url` | str | None | APIベースURL |
| `--token` | str | None | Bearerトークン |
| `--repo` | str | None | リポジトリパス |
| `--output-dir` | str | "output" | 出力先ディレクトリ |
| `--max-mb` | float | None | 1ファイルあたりの最大サイズ（MB） |
| `--stop-threshold-mb` | float | None | 累計出力上限（MB） |
| `--proxy` | str | None | プロキシURL |
| `--overwrite` | flag | False | 既存ファイル上書き |
| `--state` | str | None | PRステータスフィルタ |
| `--pr-id` | int[] | None | 取得対象PR番号（複数可） |

**プロバイダ選択ロジック:**
- 初期リリースでは全ての base-url に対して `BitbucketDCProvider` を使用
- 将来的に URL パターンで判定:
  - `github.com` を含む → `GitHubProvider`
  - それ以外 → `BitbucketDCProvider`（デフォルト）
  - GitHub Enterprise は設定ファイルの `provider` フィールドで明示的に指定

## Data Models

### PR情報データ構造

```python
# プロバイダが返すPR情報の辞書構造
PullRequestData = {
    "id": int,                    # PR番号
    "title": str,                 # PRタイトル
    "description": str,           # PR説明（本文）
    "state": str,                 # ステータス（OPEN, MERGED, DECLINED）
    "author": str,                # 作成者の表示名
    "created_date": str,          # 作成日（ISO 8601形式）
    "comments": [                 # PRコメントリスト
        {
            "author": str,        # コメント投稿者
            "text": str,          # コメント本文
            "created_date": str,  # 投稿日
        }
    ],
    "review_comments": [          # レビューコメントリスト
        {
            "author": str,        # コメント投稿者
            "text": str,          # コメント本文
            "file_path": str,     # 対象ファイルパス
            "line": int,          # 対象行番号
            "created_date": str,  # 投稿日
        }
    ],
    "diff": str,                  # 差分情報（unified diff形式）
}
```

### 設定データ構造

```python
# load_config が返す設定辞書
Config = {
    "base_url": str,                         # APIベースURL（必須）
    "token": str,                            # Bearerトークン（必須）
    "repo": str,                             # リポジトリパス（必須）
    "output_dir": str,                       # 出力先ディレクトリ
    "max_mb": Optional[float],               # 1ファイルあたりの最大サイズ
    "stop_threshold_mb": Optional[float],    # 累計出力上限
    "proxy": Optional[str],                  # プロキシURL
    "overwrite": bool,                       # 上書きフラグ
    "max_retries": int,                      # 最大リトライ回数
    "state": str,                            # PRステータスフィルタ
    "pr_ids": Optional[list[int]],           # 取得対象PR番号リスト
}
```

## Error Handling

全エラーメッセージは「現象・原因・対処方法」の3点セットで構成する。

### エラーカテゴリ

| カテゴリ | モジュール | 動作 |
|---------|-----------|------|
| YAML構文エラー | config.py | エラー表示→終了コード1 |
| 必須項目不足 | config.py | 不足項目名を表示→終了コード1 |
| 4xx HTTPエラー | http_client.py | リトライなし→エラー表示→終了コード1 |
| 5xx/接続エラー | http_client.py | 指数バックオフでリトライ→上限到達で終了コード1 |
| 出力ディレクトリ作成失敗 | markdown_writer.py | エラー表示→終了コード1 |
| ファイル書き込み失敗 | markdown_writer.py | エラー表示→終了コード1 |

### エラーメッセージテンプレート

```python
ERROR_TEMPLATE = """[エラー] {phenomenon}
  現象: {detail}
  原因: {cause}
  対処: {remediation}"""
```

### エラー出力先
- 全エラーメッセージは `sys.stderr` に出力
- 正常系メッセージ（完了通知等）は `sys.stdout` に出力
- 終了コード: 正常=0、エラー=1

## Edge Cases

### HTTP通信
- プロキシ接続タイムアウト → 接続エラーとしてリトライ対象
- Bearer トークンが空文字 → ヘッダーは送信するがAPIが401を返す → 4xxとして処理
- レスポンスボディがJSON以外 → パースエラーとして処理

### 設定管理
- YAML ファイルが空 → 空辞書として扱い、CLI引数とデフォルトで動作
- CLI 引数に None が含まれる → 未指定として無視（設定ファイル値またはデフォルトを使用）
- 設定ファイルに未知のキーが含まれる → 無視して処理続行

### Bitbucket DC プロバイダ
- リポジトリパスが短縮形式（`PROJ/repo`）→ `projects/PROJ/repos/repo` に正規化
- PRの説明が null → 空文字列として扱う
- activities レスポンスに COMMENT 以外のアクティビティ（RESCOPED等）→ フィルタリング
- 差分が巨大 → そのまま取得（サイズ制限はMarkdownライター側で制御）

### Markdown出力
- PR数が0件 → 空のMarkdownファイルは生成せず、メッセージのみ表示
- max-mb がPR1件分より小さい → 1件で1ファイルとなる（PR途中での分割はしない）
- stop-threshold-mb が既に超過 → 次のPR処理前にループを抜ける
- 出力ディレクトリが存在しない → 自動作成する
- ファイル名に使用できない文字がリポジトリ名に含まれる → 安全な文字に置換

### CLI
- 引数なしで実行 → 設定ファイル検索、必須項目チェックで適切なエラー表示
- --pr-id に不正な値（非整数） → argparse のエラー処理に委譲

## Testing Strategy

### テスト方針
- **単体テスト**: 各モジュールを独立してテスト（外部依存はモック化）
- **プロパティテスト**: 入力空間が広い処理に対してランダム入力で不変条件を検証
- **結合テスト**: CLI → config → provider → writer のフロー全体をモック付きでテスト

### テストツール
- フレームワーク: pytest
- モック: `unittest.mock`（requests のモック化）
- プロパティテスト: `hypothesis`（requirements-dev.txt に追加）

### テスト対象モジュールと観点
| モジュール | 単体テスト観点 | プロパティテスト観点 |
|-----------|--------------|-------------------|
| http_client.py | リトライ動作、エラー処理 | Bearer トークン設定、リトライ回数 |
| config.py | ファイル読み込み、バリデーション | マージ優先順位、必須項目検出 |
| providers/base.py | 抽象メソッド強制 | 不完全サブクラスの拒否 |
| providers/bitbucket_dc.py | API呼び出し、ページネーション | ステータスフィルタ、全PR取得 |
| markdown_writer.py | Markdown生成、ファイル分割 | サイズ制限遵守、全PR含有 |
| cli.py | 引数解析、フロー制御 | エラー終了コード |

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Bearer トークンがリクエストヘッダーに設定される

*For any* non-empty token string T, the HTTP client SHALL set the Authorization header to exactly `"Bearer {T}"` on every outgoing request.

**Validates: Requirements 1.3**

### Property 2: 5xx/接続エラーで指数バックオフリトライが実行される

*For any* HTTP response with status code in [500, 599] or connection error, and *for any* max_retries value N (N >= 1), the HTTP client SHALL retry exactly N times with delays following the pattern `2^attempt` seconds (1s, 2s, 4s, ...) before failing.

**Validates: Requirements 1.4, 1.5**

### Property 3: 4xxエラーではリトライが実行されない

*For any* HTTP response with status code in [400, 499], the HTTP client SHALL NOT retry and SHALL immediately report an error containing phenomenon, cause, and remediation.

**Validates: Requirements 1.7**

### Property 4: 設定マージの優先順位が保持される

*For any* configuration key K that exists in both CLI args and config file (and/or has a default value), the resolved value SHALL equal the CLI arg value if non-None, otherwise the config file value if present, otherwise the default value.

**Validates: Requirements 2.5**

### Property 5: 必須項目不足時のエラー報告

*For any* non-empty subset S of {base_url, token, repo} that is missing from the merged configuration, the error message SHALL include the names of all items in S.

**Validates: Requirements 2.7**

### Property 6: YAML設定ファイルのラウンドトリップ

*For any* valid configuration dictionary D containing supported keys and string/numeric values, writing D to YAML format and reading it back SHALL produce a dictionary equivalent to D.

**Validates: Requirements 2.1**

### Property 7: 抽象基底クラスが不完全なサブクラスのインスタンス化を拒否する

*For any* subclass of BaseProvider that does not implement all abstract methods, attempting to instantiate it SHALL raise TypeError.

**Validates: Requirements 3.6**

### Property 8: ステータスフィルタがAPIリクエストに反映される

*For any* valid PR state value (OPEN, MERGED, DECLINED), the Bitbucket DC provider SHALL include that state value as the `state` query parameter in the PR list API request.

**Validates: Requirements 4.3**

### Property 9: 指定された全PR IDが取得される

*For any* non-empty list of PR IDs, the Bitbucket DC provider SHALL make an API request for each ID in the list, and the returned result set SHALL contain exactly those PR IDs.

**Validates: Requirements 4.6**

### Property 10: PR情報から全必須フィールドが抽出される

*For any* valid Bitbucket DC API response containing a PR, the provider SHALL extract all required fields: title, description, comments, review_comments, and diff.

**Validates: Requirements 4.7**

### Property 11: ページネーションで全ページのデータが取得される

*For any* paginated API response with N pages (where isLastPage=false for pages 1..N-1 and isLastPage=true for page N), the provider SHALL fetch all N pages and return the concatenation of all values arrays.

**Validates: Requirements 4.8**

### Property 12: Markdown出力が全PR情報を含む

*For any* list of N PRs (N >= 1) passed to the Markdown writer, the concatenation of all output files SHALL contain each PR's title, description, comments, review comments, and diff.

**Validates: Requirements 5.1, 5.2**

### Property 13: ファイル分割時のサイズ制限と命名規則

*For any* max_mb value M > 0 and PR data that exceeds M MB in total, each output file SHALL be at most M MB in size (PR単位の分割のため、1PR分が上限を超える場合を除く), and 2番目以降のファイルには `_2`, `_3`, ... のインデックスが付与される。

**Validates: Requirements 5.3, 5.4**

### Property 14: 累計出力サイズが停止閾値を超えない

*For any* stop_threshold_mb value T > 0 and sufficient PR data, the total cumulative output size SHALL not exceed T MB (現在処理中のPRの完了分を含む最小超過まで).

**Validates: Requirements 5.5**

### Property 15: エラー時の終了コードとメッセージ形式

*For any* unrecoverable error during execution, the CLI SHALL exit with code 1 and write to stderr a message containing the three required components: phenomenon (現象), cause (原因), and remediation (対処).

**Validates: Requirements 6.7**
