# PR2M_Export — Pull Request to Markdown Exporter

GitサービスのリポジトリからPR（プルリクエスト）情報を取得し、AI で利活用できる Markdown 形式の文書にエクスポートするローカル CLI ツールです。

## 主な機能

- 複数Gitサービスプロバイダに対応（Bitbucket Data Center、GitHub、GitHub Enterprise）
- PRのタイトル・説明・コメント・レビューコメント・差分情報を Markdown に変換
- 複数PRの情報を単一ファイルに結合出力
- 出力ファイルサイズ制限による自動分割出力
- HTTP/HTTPS プロキシ（CONNECT トンネル）対応
- YAML 設定ファイルによる柔軟な設定管理
- Bearer トークンによる認証
- エラー時の自動リトライ（指数バックオフ）
- PR詳細取得中の進捗表示（処理件数・推定残り時間）
- `--preview` オプションによるプレビューモード（最初の1件のみ取得して確認）
- Open Knowledge Format (OKF) v0.3 バンドル形式での出力（`--output-format okf`、既定は従来の結合形式）

## 対応サービス一覧

本ツールは以下のGitサービスに対応しています。

| サービス名 | API種別 | バージョン | 備考 |
| --- | --- | --- | --- |
| Bitbucket Data Center | REST API | v1 | オンプレミス版 |
| GitHub | REST API | v3 | github.com |
| GitHub Enterprise | REST API | v3 | ベースURLが異なる（オンプレミス版） |

## 動作要件

| 項目 | 要件 |
| --- | --- |
| Python | 3.8 以上 |
| OS | Windows, macOS, Linux |

### ランタイム依存パッケージ

| パッケージ | バージョン | 用途 |
| --- | --- | --- |
| pyyaml | 6.0.2 | YAML 設定ファイルの読み込み |
| requests | 2.32.3 | Git サービス REST API との HTTP 通信 |

## インストール方法

### 1. リポジトリのクローン

```bash
git clone https://github.com/your-org/PR2M_Export.git
cd PR2M_Export
```

### 2. 依存パッケージのインストール

```bash
pip install -r requirements.txt
```

### 3. 開発用依存パッケージのインストール（任意）

テストやリンターを使用する場合は、開発用依存パッケージもインストールします。

```bash
pip install -r requirements-dev.txt
```

### 4. 設定ファイルの準備

設定ファイルテンプレートをコピーし、環境に合わせて編集します。

```bash
cp pr2m_config_sample.yaml pr2m_config.yaml
```

コピー後、`pr2m_config.yaml` を編集して `base_url`、`token`、`repo` を設定してください。

## 使い方

### 基本実行コマンド

```bash
python -m pr2m_export
```

設定ファイルまたはCLI引数で接続先情報を指定して実行します。

### 設定ファイルを使用した実行

設定ファイル `pr2m_config.yaml` をカレントディレクトリに配置している場合、引数なしで実行できます。

```bash
python -m pr2m_export
```

設定ファイルのパスを明示的に指定する場合:

```bash
python -m pr2m_export --config path/to/pr2m_config.yaml
```

### CLI引数のみで実行

設定ファイルを使用せず、すべてのパラメータをCLI引数で指定することも可能です。

```bash
python -m pr2m_export --base-url https://bitbucket.example.com/rest/api/1.0 --token your-access-token --repo projects/PROJ/repos/my-repo
```

### プレビューモード

`--preview` オプションを指定すると、最初の1件のPR情報のみを取得し、生成されるMarkdownを標準出力（stdout）に表示します。ファイルへの書き込みは行われません。設定ファイルやAPI接続が正しく構成されているかを事前に確認する際に便利です。

```bash
python -m pr2m_export --preview
```

プレビュー結果は stdout に出力されるため、リダイレクトやパイプで確認できます。通常モードとは異なり、出力ディレクトリへのファイル書き込みは一切行われません。

`--output-format okf` と併用した場合は、最初のPRの OKF 概念文書（フロントマター＋本文）だけを表示します。バンドルの `index.md` はプレビューには含まれません。

### Gitサービスごとの実行例

#### Bitbucket Data Center の場合

```bash
python -m pr2m_export \
  --base-url https://bitbucket.example.com/rest/api/1.0 \
  --token your-access-token \
  --repo projects/PROJ/repos/my-repo
```

#### GitHub の場合

```bash
python -m pr2m_export \
  --base-url https://github.com \
  --token ghp_your-github-token \
  --repo owner/repo-name
```

#### GitHub Enterprise の場合

```bash
python -m pr2m_export \
  --base-url https://github.example.com/api/v3 \
  --token ghp_your-ghe-token \
  --repo owner/repo-name
```

> **Note:** `--provider` オプションを省略した場合、`--base-url` の値からプロバイダが自動判定されます。明示的に指定する場合は `--provider github`、`--provider github-enterprise`、`--provider bitbucket-dc` のいずれかを使用してください。

## CLI引数リファレンス

### 設定の優先順位

本ツールでは、同一の設定項目に対して複数の指定方法がある場合、以下の優先順位で適用されます。

```text
CLI引数 > 設定ファイル > デフォルト値
```

CLI引数で指定した値が最優先となり、設定ファイルの値を上書きします。CLI引数で指定されなかった項目は設定ファイルの値が使用され、いずれにも指定がない場合はデフォルト値が適用されます。

### 必須項目

以下の3項目は、CLI引数または設定ファイルのいずれかで必ず指定する必要があります。

| 引数 | 型 | デフォルト値 | 説明 |
| --- | --- | --- | --- |
| `--base-url` | str | なし | APIベースURL |
| `--token` | str | なし | Bearerトークン |
| `--repo` | str | なし | リポジトリパス |

### 任意項目

| 引数 | 型 | デフォルト値 | 説明 |
| --- | --- | --- | --- |
| `--config` | str | なし | 設定ファイルパス |
| `--output-dir` | str | output | 出力先ディレクトリ |
| `--output-format` | str | markdown | 出力形式（markdown: 従来の結合形式、okf: OKF v0.3 バンドル形式） |
| `--max-mb` | float | なし | 1ファイルあたりの最大サイズ（MB） |
| `--stop-threshold-mb` | float | なし | 累計出力上限（MB） |
| `--proxy` | str | なし | プロキシURL |
| `--overwrite` | フラグ | False | 既存ファイル上書き（指定時に有効） |
| `--state` | str | MERGED | PRステータスフィルタ |
| `--pr-id` | int（複数可） | なし | 取得対象PR番号（複数指定可） |
| `--provider` | str | なし | プロバイダ種別 |
| `--preview` | フラグ | False | 最初のPR情報のみ取得しプレビュー表示 |

### `--provider` の有効値

`--provider` オプションには以下のいずれかの値を指定できます。

| 値 | 対応サービス |
| --- | --- |
| `github` | GitHub（github.com） |
| `github-enterprise` | GitHub Enterprise（オンプレミス版） |
| `bitbucket-dc` | Bitbucket Data Center |

`--provider` を省略した場合は、`--base-url` の値に基づきプロバイダが自動判定されます。

### `--pr-id` の複数指定

`--pr-id` オプションはスペース区切りで複数のPR番号を指定できます。

```bash
python -m pr2m_export --pr-id 1 2 3
```

指定しない場合は、条件に合致するすべてのPRが取得対象となります。

## 設定ファイル

PR2M_Export は YAML 形式の設定ファイル `pr2m_config.yaml` で動作パラメータを管理します。

### ファイル形式と配置場所

- フォーマット: YAML
- ファイル名: `pr2m_config.yaml`
- 配置場所: 実行時のカレントディレクトリ、または `--config` オプションで指定した任意のパス

テンプレートファイル `pr2m_config_sample.yaml` をコピーして使用してください。

### 検索順序

設定ファイルは以下の順序で検索されます。最初に見つかったファイルが使用されます。

1. `--config` オプションで指定されたパス
2. カレントディレクトリの `pr2m_config.yaml`

いずれも見つからない場合、設定ファイルなしで動作します（CLI引数で必須項目を指定する必要があります）。

> **Note:** 設定の優先順位は CLI引数 > 設定ファイル > デフォルト値 です。

### 設定項目一覧

| キー名 | 型 | 必須/任意 | デフォルト値 | 説明 |
| --- | --- | --- | --- | --- |
| `base_url` | string | 必須 | - | Git サービスの API ベース URL |
| `token` | string | 必須 | - | API 認証用 Bearer トークン |
| `repo` | string | 必須 | - | リポジトリパス |
| `output_dir` | string | 任意 | `output` | 出力先ディレクトリ |
| `output_format` | string | 任意 | `markdown` | 出力形式（`markdown` / `okf`） |
| `max_mb` | number | 任意 | - | 1ファイルあたりの最大サイズ（MB） |
| `stop_threshold_mb` | number | 任意 | - | 実行全体の累計出力上限（MB） |
| `proxy` | string | 任意 | - | HTTP/HTTPS プロキシ URL |
| `max_retries` | integer | 任意 | `3` | HTTP通信の最大リトライ回数 |
| `state` | string | 任意 | `MERGED` | 取得対象PRのステータス（OPEN, MERGED, DECLINED） |
| `provider` | string | 任意 | - | プロバイダ種別（github, github-enterprise, bitbucket-dc） |

### 設定ファイル記述例

#### Bitbucket Data Center 向け設定

```yaml
# Bitbucket Data Center 向け設定
base_url: "https://bitbucket.example.com/rest/api/1.0"
token: "your-access-token"
repo: "projects/PROJ/repos/my-repo"
output_dir: "output"
max_mb: 10
state: "MERGED"
```

#### GitHub 向け設定

```yaml
# GitHub 向け設定
base_url: "https://github.com"
token: "ghp_your-github-token"
repo: "owner/repo-name"
output_dir: "output"
state: "MERGED"
```

#### GitHub Enterprise 向け設定

```yaml
# GitHub Enterprise 向け設定
base_url: "https://github.example.com/api/v3"
token: "ghp_your-ghe-token"
repo: "owner/repo-name"
provider: "github-enterprise"
output_dir: "output"
state: "MERGED"
```

## 出力形式

出力形式は2種類あり、`--output-format` オプションまたは設定ファイルの `output_format` キーで切り替えます。既定は従来形式です。

| 形式 | 値 | 出力 |
| --- | --- | --- |
| 従来形式（既定） | `markdown` | 複数PRを結合した Markdown ファイル |
| OKF形式 | `okf` | Open Knowledge Format (OKF) v0.3 バンドル（`index.md` + PRごとに1ファイル） |

### 出力先ディレクトリ

エクスポートされた Markdown ファイルは、デフォルトで `output/` ディレクトリに出力されます。出力先は `--output-dir` オプションまたは設定ファイルの `output_dir` で変更できます。

ディレクトリが存在しない場合は自動的に作成されます。

### ファイル命名規則

出力ファイル名は以下の規則で決定されます。

#### 基本命名

```text
{リポジトリ名}_PRs.md
```

リポジトリ名に含まれるファイルシステム上の危険文字（`\ / : * ? " < > |`）はアンダースコア（`_`）に置換されます。

#### ファイル分割時の命名

`--max-mb` オプションで1ファイルあたりの最大サイズを指定した場合、サイズ超過時にファイルが分割されます。2番目以降のファイルには連番が付与されます。

```text
{リポジトリ名}_PRs.md      ← 1番目のファイル
{リポジトリ名}_PRs_2.md    ← 2番目のファイル
{リポジトリ名}_PRs_3.md    ← 3番目のファイル
```

#### 上書き禁止時のタイムスタンプSuffix

`--overwrite` オプションを指定しない場合（デフォルト動作）、同名のファイルが既に存在すると、ファイル名にタイムスタンプ Suffix が付与されます。

```text
{リポジトリ名}_PRs_YYMMDD_HHMMSS.md
```

例: `my-repo_PRs_260503_160502.md`（2026年5月3日 16:05:02 に生成）

分割時も同様に Suffix が適用されます。

```text
{リポジトリ名}_PRs_YYMMDD_HHMMSS.md
{リポジトリ名}_PRs_YYMMDD_HHMMSS_2.md
{リポジトリ名}_PRs_YYMMDD_HHMMSS_3.md
```

### 出力Markdownの構造

出力される Markdown ファイルは以下の構造で構成されます。

```markdown
# {リポジトリ名} Pull Requests

---

## PR #1: PRタイトル

- **ステータス:** MERGED
- **作成者:** username
- **作成日:** 2025-01-01T00:00:00

### 説明

PRの説明文がここに出力されます。

### コメント

#### コメント投稿者 (2025-01-01T00:00:00)

コメント内容がここに出力されます。

### レビューコメント

#### src/example.py:42 - レビュアー名 (2025-01-01T00:00:00)

レビューコメント内容がここに出力されます。

### 差分

\```diff
差分内容がここに出力されます。
\```

---

## PR #2: 次のPRタイトル
...
```

#### 構成要素の説明

| 要素 | 説明 |
| --- | --- |
| ヘッダー | `# {リポジトリ名} Pull Requests` — ファイル全体のタイトル |
| セパレータ | `---` — 各PR間の区切り線 |
| PRヘッダー | `## PR #{番号}: {タイトル}` — PR識別情報 |
| メタ情報 | ステータス・作成者・作成日の箇条書き |
| 説明 | PRの本文（Description） |
| コメント | PR全体に対するコメント（投稿者・日時付き） |
| レビューコメント | コードの特定行に対するコメント（ファイルパス:行番号・投稿者・日時付き） |
| 差分 | PRの差分情報（diff形式のコードブロック） |

> **Note:** コメント・レビューコメント・差分は、該当データが存在する場合のみ出力されます。

### OKF v0.3 バンドル形式

`--output-format okf` を指定すると、[Open Knowledge Format (OKF) v0.3](https://raw.githubusercontent.com/open-knowledge-format/open-knowledge-format/main/SPEC.md) のバンドル形式で出力します。出力先ディレクトリ配下に専用サブディレクトリを作り、そこを束ルートとします。

```bash
python -m pr2m_export --output-format okf
```

```text
output/
└── {リポジトリ名}_PRs_okf/     ← 束ルート
    ├── index.md                 ← バンドルメタデータ（okf_version: "0.3"）+ PR一覧への相対リンク
    ├── pr-1.md                  ← PRごとの概念文書（YAMLフロントマター + 本文）
    └── pr-2.md
```

PR概念文書のフロントマターには、`type: Pull Request`、`title`、`description`（PR説明の1行要約）、`resource`（PRのWeb URL）、`tags`（ラベル）、`sources`、`generated` と、`x-pr2m-state` などの拡張キーを書きます。OKFの `status` は知識のライフサイクルでありPR状態ではないため書かず、PR状態は `x-pr2m-state` に正規化して置きます。項目ごとの対応は [docs/okf-mapping.md](docs/okf-mapping.md) を参照してください。

- `--overwrite` を指定せず同名バンドルが既にある場合は、タイムスタンプSuffix付きの別バンドルを作ります。
- `--max-mb`（1ファイルあたり上限）は、PRごとに1ファイルのため適用しません。`--stop-threshold-mb`（累計上限）は適用し、打ち切った場合は出力済みPRだけを `index.md` に載せます。

## プロキシ設定

企業ネットワークなどファイアウォール環境下で本ツールを使用する場合、HTTP/HTTPS プロキシを設定できます。

### 設定方法

プロキシは以下の2つの方法で指定できます。

#### CLI引数で指定

```bash
python -m pr2m_export --proxy http://proxy.example.com:8080 --base-url https://github.com --token your-token --repo owner/repo
```

#### 設定ファイルで指定

`pr2m_config.yaml` の `proxy` キーにプロキシURLを記述します。

```yaml
base_url: "https://github.com"
token: "your-token"
repo: "owner/repo"
proxy: "http://proxy.example.com:8080"
```

> **Note:** CLI引数 `--proxy` と設定ファイルの `proxy` キーの両方が指定されている場合、CLI引数が優先されます。

### プロキシURL の形式

プロキシURLは以下の形式で指定します。

```text
http://ホスト名:ポート番号
```

例:

- `http://proxy.example.com:8080`
- `http://192.168.1.100:3128`

認証付きプロキシの場合:

```text
http://ユーザー名:パスワード@ホスト名:ポート番号
```

例:

- `http://user:password@proxy.example.com:8080`

### 通信方式

本ツールのプロキシ通信は **CONNECT トンネル方式** を採用しています。HTTPS 通信時、プロキシサーバーに対して HTTP CONNECT メソッドでトンネルを確立し、エンドツーエンドの TLS 暗号化を維持したまま通信を行います。

指定されたプロキシURLは HTTP/HTTPS 両方のリクエストに適用されます。

## エラーハンドリング

### エラーメッセージの構成

本ツールのエラーメッセージは「現象・原因・対処」の3点セットで構成されています。問題の特定と解決を迅速に行えるよう、以下の形式で出力されます。

```text
[エラー] {現象の要約}
  現象: {何が起きたか}
  原因: {なぜ起きたか}
  対処: {どうすればよいか}
```

例:

```text
[エラー] 401 Unauthorized - https://api.github.com/repos/owner/repo/pulls
  現象: 401 Unauthorized - https://api.github.com/repos/owner/repo/pulls
  原因: 認証トークンが無効または期限切れです
  対処: トークンを再生成して --token オプションまたは設定ファイルで指定してください
```

### 代表的なエラーパターンと対処方法

| エラー | 現象 | 原因 | 対処 |
| --- | --- | --- | --- |
| 401 Unauthorized | APIリクエストが認証エラーで拒否される | 認証トークンが無効または期限切れ | トークンを再生成して `--token` オプションまたは設定ファイルで指定する |
| 403 Forbidden | APIリクエストが権限エラーで拒否される | リソースへのアクセス権限がない | トークンの権限設定を確認する |
| 404 Not Found | 指定したリソースが見つからない | リポジトリパスまたはURLが不正 | `--base-url` と `--repo` の値が正しいか確認する |
| 接続エラー | サーバーへの接続に失敗する | ネットワーク不通・プロキシ設定誤り・サーバー停止 | ネットワーク接続・プロキシ設定・サーバーの稼働状況を確認する |
| 5xx Server Error | サーバー側で内部エラーが発生する | サーバー側の一時的な障害 | 時間をおいて再実行する（自動リトライ後に失敗した場合） |

### リトライ動作

5xxエラーおよび接続エラー（`ConnectionError`、`Timeout`）が発生した場合、本ツールは指数バックオフ方式で自動リトライを行います。

| 項目 | 内容 |
| --- | --- |
| リトライ対象 | 5xx サーバーエラー、接続エラー（`ConnectionError`、`Timeout`） |
| リトライ方式 | 指数バックオフ（待機時間: 1秒 → 2秒 → 4秒 ...） |
| 最大リトライ回数 | `max_retries` 設定値（デフォルト: 3回） |
| 4xx エラー | リトライなし（即座にエラー報告） |

リトライ回数は設定ファイルの `max_retries` キーまたはデフォルト値（3回）で制御されます。すべてのリトライが失敗した場合、エラーメッセージを表示して終了します。

## プロバイダ自動判定

本ツールは `--base-url` に指定された URL のパターンから、使用するプロバイダ（Gitサービス）を自動的に判定します。

### 自動判定ルール

URL の内容に基づき、以下の優先順で判定されます。

| 優先度 | URL条件 | 判定結果 |
| --- | --- | --- |
| 1 | URL に `github.com` を含む | GitHub |
| 2 | URL に `/api/v3` を含む（`github.com` を含まない） | GitHub Enterprise |
| 3 | 上記いずれにも該当しない | Bitbucket Data Center |

#### 判定例

| `--base-url` の値 | 判定結果 |
| --- | --- |
| `https://github.com` | GitHub |
| `https://api.github.com` | GitHub |
| `https://github.example.com/api/v3` | GitHub Enterprise |
| `https://ghe.corp.example.com/api/v3` | GitHub Enterprise |
| `https://bitbucket.example.com/rest/api/1.0` | Bitbucket Data Center |

### 明示指定による上書き

`--provider` オプション（CLI引数）または設定ファイルの `provider` キーでプロバイダを明示的に指定した場合、URL による自動判定は行われず、指定されたプロバイダが使用されます。

```bash
# URL は Bitbucket DC を示すが、明示指定により GitHub Enterprise として接続
python -m pr2m_export \
  --base-url https://git.example.com/rest/api/1.0 \
  --provider github-enterprise \
  --token your-token \
  --repo owner/repo
```

> **Note:** 通常は `--provider` を省略しても URL パターンから正しく判定されます。URL パターンが一般的でない場合や、判定結果を明示的に制御したい場合にのみ `--provider` を使用してください。

## プロジェクト構造

```text
PR2M_Export/
├── pr2m_export/               # メインパッケージ
│   ├── __init__.py
│   ├── cli.py                 # CLI エントリポイント（argparse、全体制御、分割出力）
│   ├── config.py              # 設定ファイル読み込み・CLI引数マージ
│   ├── providers/             # Gitサービスプロバイダ
│   │   ├── __init__.py
│   │   ├── base.py            # プロバイダ基底クラス（共通インターフェース）
│   │   ├── bitbucket_dc.py    # Bitbucket Data Center 用プロバイダ
│   │   ├── github.py          # GitHub（一般用）プロバイダ
│   │   └── github_enterprise.py  # GitHub Enterprise 用プロバイダ
│   ├── markdown_writer.py     # Markdown 生成・ファイル書き出し（従来形式）
│   ├── okf_writer.py          # OKF v0.3 バンドル生成・ファイル書き出し
│   ├── progress.py            # 進捗表示ロジック
│   └── http_client.py         # HTTP通信（プロキシ対応、リトライ、認証ヘッダー）
├── tests/                     # pytest テスト
│   ├── test_cli.py
│   ├── test_cli_properties.py
│   ├── test_progress.py
│   ├── test_progress_properties.py
│   ├── test_providers/
│   └── test_markdown_writer.py
├── output/                    # デフォルト出力先（生成された Markdown）
├── pr2m_config.yaml           # ユーザー設定（gitignore 対象）
├── pr2m_config_sample.yaml    # 設定テンプレート
├── requirements.txt           # ランタイム依存
├── requirements-dev.txt       # 開発依存
├── .pre-commit-config.yaml
└── README.md
```

### モジュール説明

| モジュール | 説明 |
| --- | --- |
| `cli.py` | 引数解析、設定読み込み、プロバイダ選択、取得〜出力の全体フロー制御、ファイル分割ロジック |
| `config.py` | YAML設定ファイルの読み込み、CLI引数との優先順位マージ、バリデーション |
| `providers/base.py` | 全プロバイダ共通のインターフェース定義（抽象基底クラス） |
| `providers/bitbucket_dc.py` | Bitbucket DC の REST API を使用したPR情報取得 |
| `providers/github.py` | GitHub の REST API を使用したPR情報取得 |
| `providers/github_enterprise.py` | GitHub Enterprise の REST API を使用したPR情報取得 |
| `markdown_writer.py` | PR情報からMarkdown文字列の生成、ファイルへの書き出し（従来形式） |
| `okf_writer.py` | PR情報から OKF v0.3 バンドル（index.md + PRごとの概念文書）の生成、ファイルへの書き出し |
| `progress.py` | PR詳細取得ループの進捗表示ロジック（処理件数・推定残り時間） |
| `http_client.py` | requests ベースのHTTP通信、プロキシ設定、Bearer認証、リトライロジック |

## ライセンス

本プロジェクトは [MIT License](LICENSE) の下で公開されています。
