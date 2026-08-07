# プロジェクト構造

```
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
│   ├── markdown_writer.py     # Markdown 生成・ファイル書き出し
│   ├── progress.py            # PR詳細取得ループの進捗表示管理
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

## モジュール責務

| モジュール | 責務 |
|---|---|
| `cli.py` | 引数解析、設定読み込み、プロバイダ選択、取得〜出力の全体フロー制御、ファイル分割ロジック |
| `config.py` | YAML設定ファイルの読み込み、CLI引数との優先順位マージ、バリデーション |
| `providers/base.py` | 全プロバイダ共通のインターフェース定義（抽象基底クラス） |
| `providers/bitbucket_dc.py` | Bitbucket DC の REST API を使用したPR情報取得 |
| `providers/github.py` | GitHub の REST API を使用したPR情報取得 |
| `providers/github_enterprise.py` | GitHub Enterprise の REST API を使用したPR情報取得 |
| `markdown_writer.py` | PR情報からMarkdown文字列の生成、ファイルへの書き出し |
| `progress.py` | PR詳細取得ループの進捗表示管理 |
| `http_client.py` | requests ベースのHTTP通信、プロキシ設定、Bearer認証、リトライロジック |

## 重要な設計制約

- プロバイダパターンにより、新しいGitサービスの追加が容易な設計とする
- 設定ファイル検索順: `--config` 指定 → カレントディレクトリ
- 設定の優先順位: CLI 引数 > 設定ファイル値 > ハードコードのデフォルト
- エラーメッセージ構成: 「現象・原因・対処方法」の3点セット
