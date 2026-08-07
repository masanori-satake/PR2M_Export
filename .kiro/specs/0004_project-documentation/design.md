# Design Document

## Overview

PR2M_Export プロジェクトの README.md を新規作成する。参照プロジェクト（C2M-Export、J2M-Export、G2M-Export）と同等のセクション構成・品質で、日本語によるプロジェクトドキュメントを提供する。

本設計はドキュメント作成のみを対象とし、ツール本体のコード変更は含まない。README.md はリポジトリルートに配置し、利用者がプロジェクトの概要から実行方法まで一貫して把握できる構成とする。

### 設計方針

- 参照プロジェクトのセクション構成を踏襲し、プロジェクト群全体の一貫性を維持する
- ソースコード（`cli.py`, `config.py`, `markdown_writer.py`, `http_client.py`）の実装に基づき、正確な情報を記載する
- CLI引数・設定ファイル項目は実装と完全に一致させる
- 利用者が上から順に読んで環境構築→実行まで完了できる流れとする

## Architecture

README.md は単一の Markdown ファイルとして以下のセクション構成で作成する。

```mermaid
graph TD
    A[プロジェクト概要] --> B[対応サービス一覧]
    B --> C[動作要件]
    C --> D[インストール方法]
    D --> E[使い方（基本実行）]
    E --> F[CLI引数リファレンス]
    F --> G[設定ファイル説明]
    G --> H[出力形式説明]
    H --> I[プロキシ設定]
    I --> J[エラーハンドリング]
    J --> K[プロバイダ自動判定]
    K --> L[プロジェクト構造]
    L --> M[ライセンス]
```

### セクション順序の根拠

1. **プロジェクト概要** — 最初に「何ができるか」を理解させる
2. **対応サービス一覧** — 自分の環境で使えるか判断する材料
3. **動作要件** — セットアップ前の前提確認
4. **インストール方法** — 環境構築手順
5. **使い方** — すぐに実行できる最小限の例
6. **CLI引数リファレンス** — 詳細なオプション説明
7. **設定ファイル説明** — 繰り返し実行時の設定方法
8. **出力形式説明** — 出力結果の理解
9. **プロキシ設定** — 企業環境向けの追加情報
10. **エラーハンドリング** — トラブルシューティング
11. **プロバイダ自動判定** — 内部動作の理解
12. **プロジェクト構造** — 開発者向け情報
13. **ライセンス** — 末尾に法的情報

## Components and Interfaces

本設計のコンポーネントは README.md の各セクションそのものである。

### セクション一覧と情報ソース

| セクション | 情報ソース | 要件 |
|---|---|---|
| プロジェクト概要 | `pyproject.toml`, product.md | Req 1 |
| 対応サービス一覧 | `providers/` ディレクトリ構造 | Req 2 |
| 動作要件 | `pyproject.toml`, `requirements.txt` | Req 3 |
| インストール方法 | `requirements.txt`, `requirements-dev.txt`, `pr2m_config_sample.yaml` | Req 4 |
| 使い方 | `cli.py` の argparse 定義 | Req 5 |
| CLI引数リファレンス | `cli.py` の `_parse_args()` 関数 | Req 6 |
| 設定ファイル説明 | `config.py`, `pr2m_config_sample.yaml` | Req 7 |
| 出力形式説明 | `markdown_writer.py` の命名・分割ロジック | Req 8 |
| プロキシ設定 | `http_client.py` のプロキシ設定 | Req 9 |
| エラーハンドリング | `cli.py`, `http_client.py` のエラー出力形式 | Req 10 |
| プロバイダ自動判定 | `cli.py` の `_detect_provider_by_url()` | Req 11 |
| ライセンス | `LICENSE` ファイル | Req 12 |
| プロジェクト構造 | structure.md, ディレクトリ実態 | Req 13 |

### CLI引数の正確な定義（実装準拠）

`cli.py` の `_parse_args()` から抽出した全引数:

| 引数 | 型 | デフォルト | 説明 |
|---|---|---|---|
| `--config` | str | None | 設定ファイルパス |
| `--base-url` | str | None | APIベースURL |
| `--token` | str | None | Bearerトークン |
| `--repo` | str | None | リポジトリパス |
| `--output-dir` | str | None（デフォルト: output） | 出力先ディレクトリ |
| `--max-mb` | float | None | 1ファイルあたりの最大サイズ（MB） |
| `--stop-threshold-mb` | float | None | 累計出力上限（MB） |
| `--proxy` | str | None | プロキシURL |
| `--overwrite` | flag | False | 既存ファイル上書き |
| `--state` | str | None（デフォルト: MERGED） | PRステータスフィルタ |
| `--pr-id` | int（複数可） | None | 取得対象PR番号 |
| `--provider` | str | None | プロバイダ種別 |

### 設定ファイル項目（実装準拠）

`config.py` と `pr2m_config_sample.yaml` から抽出:

| キー | 型 | 必須 | デフォルト | 説明 |
|---|---|---|---|---|
| `base_url` | string | ○ | - | APIベースURL |
| `token` | string | ○ | - | Bearerトークン |
| `repo` | string | ○ | - | リポジトリパス |
| `output_dir` | string | - | output | 出力先ディレクトリ |
| `max_mb` | number | - | - | 1ファイルあたりの最大サイズ（MB） |
| `stop_threshold_mb` | number | - | - | 累計出力上限（MB） |
| `proxy` | string | - | - | プロキシURL |
| `max_retries` | integer | - | 3 | 最大リトライ回数 |
| `state` | string | - | MERGED | PRステータス |
| `provider` | string | - | - | プロバイダ種別 |

### プロバイダ自動判定ルール（実装準拠）

`cli.py` の `_detect_provider_by_url()` に基づく:

1. URL に `github.com` を含む → **GitHub**
2. URL に `/api/v3` を含む（github.com は含まない） → **GitHub Enterprise**
3. それ以外 → **Bitbucket Data Center**

明示指定（`--provider` または設定ファイルの `provider`）が自動判定より優先される。

### 出力ファイル命名規則（実装準拠）

`markdown_writer.py` の `_resolve_filename()`, `_generate_suffix()` に基づく:

- 基本名: `{リポジトリ名}_PRs.md`
- 分割時: `{リポジトリ名}_PRs_2.md`, `{リポジトリ名}_PRs_3.md`, ...
- 上書き禁止時: `{リポジトリ名}_PRs_YYMMDD_HHMMSS.md`
- ファイル名の危険文字（`\ / : * ? " < > |`）はアンダースコアに置換

## Data Models

本機能はドキュメント作成のみであり、新規データモデルの定義は不要。

README.md のコンテンツ構造（セクション構成）は Architecture セクションで定義済み。

## Error Handling

ドキュメント作成フェーズにおけるエラーハンドリングは不要（コード変更なし）。

README.md 内でエラーハンドリングの説明セクションを記載する際は、以下の実装に基づく情報を正確に記述する:

### エラーメッセージフォーマット

```
[エラー] {現象の要約}
  現象: {何が起きたか}
  原因: {なぜ起きたか}
  対処: {どうすればよいか}
```

### 代表的なエラーパターン

| エラー | 原因 | 対処 |
|---|---|---|
| 401 Unauthorized | トークンが無効または期限切れ | トークンを再生成して指定 |
| 403 Forbidden | アクセス権限不足 | トークンの権限設定を確認 |
| 404 Not Found | リポジトリパスが不正 | base-url とリポジトリパスを確認 |
| 接続エラー | ネットワーク不通 | ネットワーク・プロキシ・サーバー稼働状況を確認 |
| 5xx Server Error | サーバー側エラー | 時間をおいて再実行 |

### リトライ動作

- 対象: 5xxエラーおよび接続エラー（`ConnectionError`, `Timeout`）
- 方式: 指数バックオフ（1秒, 2秒, 4秒 ...）
- 最大回数: `max_retries` 設定値（デフォルト3回）
- 4xxエラー: リトライなし（即座にエラー報告）

## Testing Strategy

本機能はドキュメント作成のみであり、Property-Based Testing は適用対象外である。

### PBT が適用外である理由

- README.md は静的なドキュメントファイルであり、入力/出力を持つコードではない
- テスト対象は「テキストコンテンツの正確性と構造の完全性」であり、ランダム入力による検証は意味をなさない
- 参照プロジェクトとの構造一致は人間のレビューで検証すべき品質基準である

### テスト方針

| 検証項目 | 検証方法 |
|---|---|
| セクション構成の完全性 | レビューチェックリストによる目視確認 |
| CLI引数情報の正確性 | `cli.py` の実装との突き合わせ確認 |
| 設定ファイル情報の正確性 | `config.py` / `pr2m_config_sample.yaml` との突き合わせ確認 |
| 出力形式情報の正確性 | `markdown_writer.py` の実装との突き合わせ確認 |
| プロバイダ判定ルールの正確性 | `cli.py` の `_detect_provider_by_url()` との突き合わせ確認 |
| Markdown構文の正確性 | Markdownプレビューでの表示確認 |
| 参照プロジェクトとの構成一致 | 構成比較による確認 |
| 日本語の自然さ | 人間レビュー |

### レビューチェックリスト

タスク実行時に以下を確認する:

- [ ] 全13要件のセクションが存在すること
- [ ] CLI引数の表が `_parse_args()` と完全に一致すること
- [ ] 設定ファイル項目が `pr2m_config_sample.yaml` と一致すること
- [ ] プロバイダ自動判定ルールが `_detect_provider_by_url()` と一致すること
- [ ] 出力形式の説明が `markdown_writer.py` の実装と一致すること
- [ ] エラーメッセージ形式が実装と一致すること
- [ ] Markdown構文が正しくレンダリングされること
- [ ] すべてのコードブロック例が正しい構文であること
