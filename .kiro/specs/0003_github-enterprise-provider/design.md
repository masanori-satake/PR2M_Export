# Design Document

## Introduction

本ドキュメントは PR2M_Export プロジェクトへの GitHub Enterprise プロバイダ追加およびプロバイダ選択ロジックのハイブリッド方式（明示指定 + URL自動判定）への再設計の技術設計を定義する。

## Architecture Overview

```
┌─────────────────────────────────────────────────────┐
│                    cli.py                            │
│  (argparse, フロー制御, プロバイダ選択, 分割出力)       │
│  _select_provider: provider明示指定 or URL自動判定    │
└────────┬───────────────┬───────────────┬────────────┘
         │               │               │
         ▼               ▼               ▼
┌────────────┐  ┌────────────────────────┐  ┌──────────────────┐
│  config.py │  │ providers/             │  │ markdown_writer.py│
│  (設定管理) │  │  base.py               │  │ (Markdown生成)    │
└────────────┘  │  bitbucket_dc.py       │  └──────────────────┘
                │  github.py             │
                │  github_enterprise.py  │ ← NEW（継承）
                └───────────┬────────────┘
                            │
                            ▼
                    ┌────────────────┐
                    │ http_client.py │
                    │ (HTTP通信)      │
                    └────────────────┘
```

**継承関係:**

```
BaseProvider (ABC)
├── BitbucketDCProvider
└── GitHubProvider
    └── GitHubEnterpriseProvider  ← NEW（最小差分継承）
```

**変更対象モジュール:**

| モジュール | 変更種別 | 概要 |
|-----------|---------|------|
| `pr2m_export/providers/github_enterprise.py` | 新規作成 | GitHubEnterpriseProvider 実装（GitHubProvider 継承） |
| `pr2m_export/cli.py` | 修正 | `_select_provider` をハイブリッド方式に再設計、`--provider` オプション追加 |
| `pr2m_export/providers/__init__.py` | 修正 | GitHubEnterpriseProvider のエクスポート追加 |

**データフロー（プロバイダ選択）:**

```
┌──────────────────────────────────────────────────────────┐
│ _select_provider(config, http_client)                    │
├──────────────────────────────────────────────────────────┤
│ 1. config["provider"] を取得                              │
│ 2. provider が指定されている場合:                           │
│    ├─ "github"            → GitHubProvider               │
│    ├─ "github-enterprise" → GitHubEnterpriseProvider     │
│    ├─ "bitbucket-dc"      → BitbucketDCProvider          │
│    └─ その他              → エラー終了                     │
│ 3. provider が未指定 (None) の場合:                        │
│    ├─ base_url に "github.com" を含む → GitHubProvider    │
│    ├─ base_url に "/api/v3" を含む    → GHE Provider     │
│    └─ それ以外                        → BitbucketDC      │
└──────────────────────────────────────────────────────────┘
```

## Components

### 1. providers/github_enterprise.py — GitHub Enterprise プロバイダ（新規）

**責務:** GitHub Enterprise REST API v3 を使用した PR 情報取得。GitHubProvider を継承し、ベースURL構築のみオーバーライドする。

```python
"""GitHub Enterprise プロバイダ。GitHubProvider を継承し、ベースURL構築のみ変更する。"""

from __future__ import annotations

from typing import Optional

from pr2m_export.http_client import HttpClient
from pr2m_export.providers.github import GitHubProvider


class GitHubEnterpriseProvider(GitHubProvider):
    """GitHub Enterprise（オンプレミス版）用プロバイダ。

    GitHubProvider を継承し、ベースURL構築ロジックのみをオーバーライドする。
    GitHub Enterprise REST API v3 は github.com 版と同一のエンドポイントパスを持つが、
    ベースURLが https://{hostname}/api/v3 形式となる。
    """

    def __init__(
        self,
        http_client: HttpClient,
        base_url: str,
        repo: str,
        state: str = "merged",
        pr_ids: Optional[list[int]] = None,
    ) -> None:
        """GitHub Enterprise プロバイダを初期化する。

        GitHubProvider と異なり、base_url を固定値に変換せずそのまま使用する。

        Args:
            http_client: HTTP通信クライアント
            base_url: GitHub Enterprise API ベースURL
                      （例: https://github.example.com/api/v3）
            repo: リポジトリパス（{owner}/{repo} 形式）
            state: 取得対象PRステータス（merged, open, closed）
            pr_ids: 取得対象PR番号リスト（省略時は全PR）

        Raises:
            SystemExit: repo が {owner}/{repo} 形式でない場合
        """
        # 親クラスの __init__ を呼び出す
        # 親クラスは base_url.rstrip("/") を self._base_url に設定する
        # GitHub Enterprise では base_url をそのまま使用する（固定URL変換なし）
        super().__init__(
            http_client=http_client,
            base_url=base_url,
            repo=repo,
            state=state,
            pr_ids=pr_ids,
        )
```

**設計ポイント:**

- `__init__` で `super().__init__()` を呼ぶだけ
- 親クラスの `__init__` が `base_url.rstrip("/")` を実行するため、末尾スラッシュの正規化は自動的に処理される
- メソッドのオーバーライドは一切不要（エンドポイントパスが同一のため）
- GitHubProvider と GitHubEnterpriseProvider の唯一の差異は、CLI 側での base_url の渡し方:
  - GitHubProvider: CLI が `"https://api.github.com"` を固定で渡す
  - GitHubEnterpriseProvider: CLI がユーザー指定の base_url をそのまま渡す

### 2. cli.py — プロバイダ選択ロジック再設計

**変更内容:**
1. `--provider` オプション追加
2. `_select_provider` をハイブリッド方式に再設計

**argparse 追加:**

```python
parser.add_argument(
    "--provider",
    type=str,
    default=None,
    help="プロバイダ種別（github, github-enterprise, bitbucket-dc）",
)
```

**プロバイダ選択ロジック:**

```python
from pr2m_export.providers.github import GitHubProvider
from pr2m_export.providers.github_enterprise import GitHubEnterpriseProvider


# 有効なプロバイダ名の定数
_VALID_PROVIDERS = {"github", "github-enterprise", "bitbucket-dc"}


def _select_provider(config: Dict[str, Any], http_client: HttpClient) -> BaseProvider:
    """プロバイダを選択・生成する。

    選択方式:
      1. config["provider"] が指定されている場合 → 明示指定に従う
      2. config["provider"] が未指定の場合 → base_url パターンで自動判定

    Args:
        config: マージ済み設定辞書
        http_client: HTTP通信クライアント

    Returns:
        選択されたプロバイダインスタンス

    Raises:
        SystemExit: 不正なプロバイダ名が指定された場合
    """
    provider_name = config.get("provider")
    base_url = config["base_url"]

    # 明示指定がある場合
    if provider_name is not None:
        return _create_provider_by_name(provider_name, config, http_client)

    # URL自動判定
    return _detect_provider_by_url(base_url, config, http_client)


def _create_provider_by_name(
    provider_name: str, config: Dict[str, Any], http_client: HttpClient
) -> BaseProvider:
    """プロバイダ名に基づいてインスタンスを生成する。

    Args:
        provider_name: プロバイダ識別名
        config: マージ済み設定辞書
        http_client: HTTP通信クライアント

    Returns:
        生成されたプロバイダインスタンス

    Raises:
        SystemExit: 不正なプロバイダ名が指定された場合
    """
    if provider_name not in _VALID_PROVIDERS:
        _error_exit(
            phenomenon="不明なプロバイダが指定されました",
            cause=(
                "provider に指定できる値は "
                "github, github-enterprise, bitbucket-dc のいずれかです"
            ),
            remediation=(
                "--provider オプションまたは設定ファイルの "
                "provider 値を修正してください"
            ),
        )

    if provider_name == "github":
        return GitHubProvider(
            http_client=http_client,
            base_url="https://api.github.com",
            repo=config["repo"],
            state=config.get("state", "merged"),
            pr_ids=config.get("pr_ids"),
        )

    if provider_name == "github-enterprise":
        return GitHubEnterpriseProvider(
            http_client=http_client,
            base_url=config["base_url"],
            repo=config["repo"],
            state=config.get("state", "merged"),
            pr_ids=config.get("pr_ids"),
        )

    # provider_name == "bitbucket-dc"
    return BitbucketDCProvider(
        http_client=http_client,
        base_url=config["base_url"],
        repo=config["repo"],
        state=config.get("state", "MERGED"),
        pr_ids=config.get("pr_ids"),
    )


def _detect_provider_by_url(
    base_url: str, config: Dict[str, Any], http_client: HttpClient
) -> BaseProvider:
    """base_url パターンに基づいてプロバイダを自動判定・生成する。

    判定ルール:
      1. "github.com" を含む → GitHubProvider
      2. "/api/v3" を含むが "github.com" を含まない → GitHubEnterpriseProvider
      3. それ以外 → BitbucketDCProvider

    Args:
        base_url: APIベースURL
        config: マージ済み設定辞書
        http_client: HTTP通信クライアント

    Returns:
        生成されたプロバイダインスタンス
    """
    if "github.com" in base_url:
        return GitHubProvider(
            http_client=http_client,
            base_url="https://api.github.com",
            repo=config["repo"],
            state=config.get("state", "merged"),
            pr_ids=config.get("pr_ids"),
        )

    if "/api/v3" in base_url:
        return GitHubEnterpriseProvider(
            http_client=http_client,
            base_url=base_url,
            repo=config["repo"],
            state=config.get("state", "merged"),
            pr_ids=config.get("pr_ids"),
        )

    # デフォルト: Bitbucket DC
    return BitbucketDCProvider(
        http_client=http_client,
        base_url=base_url,
        repo=config["repo"],
        state=config.get("state", "MERGED"),
        pr_ids=config.get("pr_ids"),
    )
```

### 3. providers/__init__.py — エクスポート追加

```python
"""プロバイダパッケージ。Gitサービスごとのプロバイダ実装を格納する。"""

from pr2m_export.providers.bitbucket_dc import BitbucketDCProvider
from pr2m_export.providers.github import GitHubProvider
from pr2m_export.providers.github_enterprise import GitHubEnterpriseProvider

__all__ = ["BitbucketDCProvider", "GitHubProvider", "GitHubEnterpriseProvider"]
```

## Data Models

### config 辞書の追加フィールド

```python
# マージ済み設定辞書に追加されるフィールド
{
    # 既存フィールド（変更なし）
    "base_url": str,        # APIベースURL
    "token": str,           # Bearerトークン
    "repo": str,            # リポジトリパス
    "output_dir": str,      # 出力先ディレクトリ
    "state": str,           # PRステータスフィルタ
    "pr_ids": list[int],    # 対象PR番号リスト
    ...

    # 追加フィールド
    "provider": Optional[str],  # プロバイダ種別（None = URL自動判定）
                                # 有効値: "github", "github-enterprise", "bitbucket-dc"
}
```

### pr2m_config.yaml の追加フィールド

```yaml
# 既存フィールド
base_url: "https://github.example.com/api/v3"
token: "ghp_..."
repo: "owner/repo-name"

# 追加フィールド
provider: "github-enterprise"  # 省略可能。省略時はURL自動判定
```

## Error Handling

### プロバイダ選択時のエラー

| 状況 | 現象 | 原因 | 対処 |
|------|------|------|------|
| 不正な provider 値 | 不明なプロバイダが指定されました | provider に指定できる値は github, github-enterprise, bitbucket-dc のいずれかです | --provider オプションまたは設定ファイルの provider 値を修正してください |

### GitHubEnterpriseProvider のエラーハンドリング

GitHubEnterpriseProvider は GitHubProvider を完全に継承するため、独自のエラーハンドリングは追加しない:

| 状況 | 継承元 | 動作 |
|------|--------|------|
| repo 形式不正 | GitHubProvider._validate_repo | 「現象・原因・対処」形式で SystemExit |
| Rate Limit | GitHubProvider._handle_rate_limit | Reset 時刻まで待機してリトライ |
| API 4xx エラー | HttpClient | 「現象・原因・対処」形式で SystemExit |
| API 5xx エラー | HttpClient | 指数バックオフリトライ → 上限到達で SystemExit |
| 接続エラー | HttpClient | 指数バックオフリトライ → 上限到達で SystemExit |

## Edge Cases

### GitHubEnterpriseProvider

- `base_url` 末尾にスラッシュ（例: `https://ghe.example.com/api/v3/`）→ 親クラスの `base_url.rstrip("/")` で正規化
- `base_url` が空文字列 → 必須項目バリデーション（config.py）で事前に弾かれる
- `base_url` に "github.com" と "/api/v3" の両方を含む（例: `https://github.com/api/v3`）→ URL自動判定では "github.com" 条件が先に評価されるため GitHubProvider が選択される（ただし明示指定があればそちらが優先）

### プロバイダ選択ロジック

- `provider` に大文字混在（例: "GitHub"）→ そのまま比較するため不正値としてエラー
- `provider` に空文字列 → 不正値としてエラー
- `provider` に前後空白（例: " github "）→ 不正値としてエラー（config.py は strip しない）
- `base_url` が `https://api.github.com` → "github.com" を含むので GitHubProvider（自動判定時）
- `base_url` が `https://github.example.com`（"/api/v3" なし）→ "github.com" を含まず "/api/v3" も含まないので BitbucketDCProvider（自動判定時）
- `base_url` が `https://github.example.com/api/v3` → "github.com" を含まないが "/api/v3" を含むので GitHubEnterpriseProvider（自動判定時）

### 設定マージ

- CLI `--provider github` + 設定ファイル `provider: bitbucket-dc` → CLI 引数が優先（"github" が採用）
- CLI `--provider` 未指定 + 設定ファイル `provider: github-enterprise` → 設定ファイルの値を使用
- 両方未指定 → `provider` キーが config 辞書に存在しない or None → URL 自動判定にフォールバック

## Testing Strategy

### テスト方針

- **単体テスト**: GitHubEnterpriseProvider の継承動作、プロバイダ選択ロジックの各パス
- **プロパティテスト**: URL自動判定の網羅性、provider明示指定の優先性、不正値バリデーション
- **後方互換テスト**: 既存のBitbucket DC・GitHub選択パスが壊れないことを確認

### テストファイル構成

| ファイル | テスト対象 |
|---------|-----------|
| `tests/test_providers/test_github_enterprise.py` | GitHubEnterpriseProvider の継承動作・URL構築 |
| `tests/test_cli.py` | プロバイダ選択ロジック（ハイブリッド方式全体） |

### テスト対象と観点

| テスト対象 | 単体テスト | プロパティテスト |
|-----------|-----------|----------------|
| GitHubEnterpriseProvider 継承確認 | isinstance チェック、メソッド存在確認 | — |
| ベースURL構築（末尾スラッシュ正規化） | 具体例で確認 | ランダムURLでの正規化 |
| `_select_provider` provider明示指定 | 各有効値でのインスタンス型確認 | ランダムURL × provider指定での優先性 |
| `_select_provider` URL自動判定 | 代表的URL3パターン | ランダムURLでの判定正確性 |
| `_select_provider` 不正provider値 | 代表的不正値 | 有効3値以外のランダム文字列 |
| `--provider` argparse | パース確認 | — |
| config マージ（provider フィールド） | 優先順位確認 | — |

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: エンドポイントURL構築の正確性

*For any* 有効な base_url 文字列（末尾スラッシュの有無を問わない）と有効な `{owner}/{repo}` 形式のリポジトリパスに対して、GitHubEnterpriseProvider が構築するエンドポイントURLは `{base_url.rstrip("/")}/repos/{owner}/{repo}/pulls` 形式であり、ダブルスラッシュを含まない

**Validates: Requirements 1.2, 5.1, 5.2, 5.3**

### Property 2: URL自動判定の網羅性と相互排他性

*For any* URL文字列と provider 未指定の設定に対して、`_detect_provider_by_url` は必ず以下の3つのうち正確に1つのプロバイダを選択する: (1) "github.com" を含む → GitHubProvider、(2) "github.com" を含まず "/api/v3" を含む → GitHubEnterpriseProvider、(3) いずれも含まない → BitbucketDCProvider

**Validates: Requirements 3.1, 3.2, 3.3, 7.1, 7.2**

### Property 3: provider 明示指定の優先性

*For any* 有効な provider 名（"github", "github-enterprise", "bitbucket-dc"）と任意の base_url の組合せに対して、`_select_provider` は base_url のパターンに関わらず、常に provider 名に対応するプロバイダクラスのインスタンスを返す

**Validates: Requirements 2.1, 2.2, 2.3, 2.5**

### Property 4: 不正 provider 値の拒否

*For any* 有効値セット {"github", "github-enterprise", "bitbucket-dc"} に含まれない非 None の文字列が provider に指定された場合、`_select_provider` は SystemExit を発生させる

**Validates: Requirements 2.6**
