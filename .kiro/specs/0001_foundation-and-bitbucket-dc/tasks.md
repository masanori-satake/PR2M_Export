# Implementation Plan: Foundation and Bitbucket DC Provider

## Overview

PR2M_Export プロジェクトの基盤モジュールと Bitbucket Data Center プロバイダを実装する。プロジェクト初期セットアップから始め、各モジュールを依存関係の順序に従って段階的に構築し、最終的に CLI エントリポイントで全モジュールを統合する。

## Tasks

- [x] 1. プロジェクト初期セットアップ
  - [x] 1.1 プロジェクト構造とパッケージ設定ファイルを作成する
    - `requirements.txt` に `pyyaml` と `requests` を記載
    - `requirements-dev.txt` に `pytest`, `hypothesis`, `ruff` を記載
    - `pyproject.toml` に Ruff 設定とプロジェクトメタデータを記載
    - `pr2m_export/__init__.py` を作成
    - `pr2m_export/providers/__init__.py` を作成
    - `tests/__init__.py` を作成
    - `tests/test_providers/__init__.py` を作成
    - _Requirements: 全体基盤_

- [x] 2. HTTP通信モジュールの実装
  - [x] 2.1 `pr2m_export/http_client.py` を実装する
    - `HttpClient` クラスを作成（`__init__`, `get` メソッド）
    - Bearer トークンを Authorization ヘッダーに設定
    - プロキシ URL を requests セッションに設定
    - 5xx / 接続エラーで指数バックオフリトライを実行（`delay = 2 ** attempt` 秒）
    - 4xx エラーはリトライなしで即座にエラー報告
    - 最大リトライ回数到達時に「現象・原因・対処」形式でエラー出力し SystemExit を送出
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7_

  - [ ]* 2.2 `tests/test_http_client.py` に単体テストを作成する
    - requests.Session.get をモック化してテスト
    - Bearer トークンヘッダー設定の検証
    - プロキシ設定の検証
    - 5xx レスポンスでのリトライ動作検証
    - 接続エラーでのリトライ動作検証
    - 4xx レスポンスでのリトライなし検証
    - リトライ上限到達時の SystemExit 検証
    - エラーメッセージが3点セット形式か検証
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7_

  - [ ]* 2.3 Property テスト: Bearer トークンヘッダー設定
    - **Property 1: Bearer トークンがリクエストヘッダーに設定される**
    - **Validates: Requirements 1.3**

  - [ ]* 2.4 Property テスト: 5xx/接続エラーでの指数バックオフリトライ
    - **Property 2: 5xx/接続エラーで指数バックオフリトライが実行される**
    - **Validates: Requirements 1.4, 1.5**

  - [ ]* 2.5 Property テスト: 4xxエラーでリトライなし
    - **Property 3: 4xxエラーではリトライが実行されない**
    - **Validates: Requirements 1.7**

- [x] 3. 設定管理モジュールの実装
  - [x] 3.1 `pr2m_export/config.py` を実装する
    - `load_config` 関数: YAML読み込み + CLI引数マージ + バリデーション
    - `_find_config_file` 関数: --config 指定パス → CWD の pr2m_config.yaml を検索
    - `_validate_required` 関数: base_url, token, repo の存在チェック
    - DEFAULTS 辞書と REQUIRED_KEYS リストを定義
    - YAML構文エラー時は「現象・原因・対処」形式でエラー出力
    - 必須項目不足時は不足項目名を含むエラーメッセージを出力
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7_

  - [ ]* 3.2 `tests/test_config.py` に単体テストを作成する
    - YAML ファイル読み込みの検証
    - --config 指定パスの読み込み検証
    - CWD の pr2m_config.yaml 検索動作検証
    - 設定ファイル未発見時の動作検証
    - CLI引数 > 設定ファイル > デフォルトの優先順位検証
    - YAML構文エラー時の SystemExit 検証
    - 必須項目不足時のエラーメッセージ検証
    - 空 YAML ファイルの処理検証
    - 未知キーの無視検証
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7_

  - [ ]* 3.3 Property テスト: 設定マージの優先順位
    - **Property 4: 設定マージの優先順位が保持される**
    - **Validates: Requirements 2.5**

  - [ ]* 3.4 Property テスト: 必須項目不足時のエラー報告
    - **Property 5: 必須項目不足時のエラー報告**
    - **Validates: Requirements 2.7**

  - [ ]* 3.5 Property テスト: YAML設定のラウンドトリップ
    - **Property 6: YAML設定ファイルのラウンドトリップ**
    - **Validates: Requirements 2.1**

- [x] 4. Checkpoint - HTTP通信と設定管理の検証
  - Ensure all tests pass, ask the user if questions arise.

- [x] 5. プロバイダ基底クラスの実装
  - [x] 5.1 `pr2m_export/providers/base.py` を実装する
    - `BaseProvider` 抽象基底クラスを作成
    - `list_pull_requests`, `get_pull_request_detail`, `get_comments`, `get_review_comments`, `get_diff` の5つの抽象メソッドを定義
    - 各メソッドに日本語 docstring を記載
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6_

  - [ ]* 5.2 `tests/test_providers/test_base.py` に単体テストを作成する
    - 不完全なサブクラス（一部メソッド未実装）のインスタンス化が TypeError を送出することを検証
    - 全メソッド実装済みサブクラスのインスタンス化が成功することを検証
    - _Requirements: 3.6_

  - [ ]* 5.3 Property テスト: 不完全サブクラスの拒否
    - **Property 7: 抽象基底クラスが不完全なサブクラスのインスタンス化を拒否する**
    - **Validates: Requirements 3.6**

- [x] 6. Bitbucket Data Center プロバイダの実装
  - [x] 6.1 `pr2m_export/providers/bitbucket_dc.py` を実装する
    - `BitbucketDCProvider` クラスを `BaseProvider` を継承して作成
    - `_normalize_repo_path` メソッド: 短縮形式を正規化
    - `_paginate` メソッド: isLastPage / nextPageStart ベースのページネーション処理
    - `list_pull_requests`: state パラメータ付きで PR 一覧取得（ページネーション対応）
    - `get_pull_request_detail`: 個別 PR の詳細取得
    - `get_comments`: activities エンドポイントから COMMENT アクティビティをフィルタリング
    - `get_review_comments`: activities エンドポイントからインラインコメントを抽出
    - `get_diff`: diff エンドポイントから差分テキストを取得
    - pr_ids 指定時は指定 PR のみ取得
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 4.8, 4.9_

  - [ ]* 6.2 `tests/test_providers/test_bitbucket_dc.py` に単体テストを作成する
    - HttpClient をモック化してテスト
    - PR一覧取得（state パラメータ検証）
    - PR詳細取得の検証
    - コメント取得とアクティビティフィルタリングの検証
    - レビューコメント取得の検証
    - 差分取得の検証
    - ページネーション処理（複数ページ）の検証
    - pr_ids 指定時の個別取得検証
    - リポジトリパス正規化の検証
    - PR 説明が null の場合の処理検証
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 4.8, 4.9_

  - [ ]* 6.3 Property テスト: ステータスフィルタの反映
    - **Property 8: ステータスフィルタがAPIリクエストに反映される**
    - **Validates: Requirements 4.3**

  - [ ]* 6.4 Property テスト: 全PR IDの取得
    - **Property 9: 指定された全PR IDが取得される**
    - **Validates: Requirements 4.6**

  - [ ]* 6.5 Property テスト: ページネーションで全ページ取得
    - **Property 11: ページネーションで全ページのデータが取得される**
    - **Validates: Requirements 4.8**

- [x] 7. Markdown生成・出力モジュールの実装
  - [x] 7.1 `pr2m_export/markdown_writer.py` を実装する
    - `MarkdownWriter` クラスを作成
    - `_format_pr` メソッド: 単一PR情報をMarkdown文字列に変換
    - `write` メソッド: PR情報リストをファイル出力（分割ロジック含む）
    - `_resolve_filename` メソッド: ファイル名解決（Index、Suffix付与）
    - `_generate_suffix` メソッド: タイムスタンプ生成（_YYMMDD_HHMMSS形式）
    - max_mb によるファイル分割（PR単位で分割、PR途中では分割しない）
    - stop_threshold_mb による累計出力制限
    - overwrite=False 時の Suffix 付与
    - 出力ディレクトリの自動作成
    - ファイル名に使用できない文字の置換
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 5.7, 5.8, 5.9_

  - [ ]* 7.2 `tests/test_markdown_writer.py` に単体テストを作成する
    - 単一PR の Markdown 生成内容検証
    - 複数PR の結合出力検証
    - ファイル分割（max_mb 超過時）の動作検証
    - 分割ファイルの命名規則（_2, _3）検証
    - 累計出力制限（stop_threshold_mb）の動作検証
    - 出力ディレクトリ自動作成の検証
    - overwrite=True 時の上書き検証
    - overwrite=False 時の Suffix 付与検証
    - PR数が0件の場合の動作検証
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 5.7, 5.8, 5.9_

  - [ ]* 7.3 Property テスト: 全PR情報の含有
    - **Property 12: Markdown出力が全PR情報を含む**
    - **Validates: Requirements 5.1, 5.2**

  - [ ]* 7.4 Property テスト: ファイル分割時のサイズ制限
    - **Property 13: ファイル分割時のサイズ制限と命名規則**
    - **Validates: Requirements 5.3, 5.4**

  - [ ]* 7.5 Property テスト: 累計出力サイズの停止閾値
    - **Property 14: 累計出力サイズが停止閾値を超えない**
    - **Validates: Requirements 5.5**

- [x] 8. Checkpoint - プロバイダとMarkdownライターの検証
  - Ensure all tests pass, ask the user if questions arise.

- [x] 9. CLIエントリポイントの実装
  - [x] 9.1 `pr2m_export/cli.py` を実装する
    - `_parse_args` 関数: argparse で全CLI引数を定義
    - `_select_provider` 関数: base_url に基づいてプロバイダを生成（初期は BitbucketDCProvider のみ）
    - `_error_exit` 関数: stderr にエラー出力して終了コード1で終了
    - `main` 関数: 設定読込→プロバイダ生成→PR取得→Markdown出力の全体フロー制御
    - PR 取得後に各 PR の詳細・コメント・レビューコメント・差分を取得してデータ構造を構築
    - 正常完了時に出力ファイルパスと件数を stdout に表示
    - `if __name__ == "__main__": main()` ガードを設置
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 6.7, 6.8_

  - [ ]* 9.2 `tests/test_cli.py` に単体テストを作成する
    - argparse の引数解析検証（全引数）
    - 設定マネージャとの連携検証
    - プロバイダ選択ロジックの検証
    - 正常完了時のメッセージ出力検証
    - エラー時の stderr 出力と終了コード検証
    - `python -m pr2m_export.cli` での実行可能性検証
    - 各モジュールをモック化した統合フローテスト
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 6.7, 6.8_

  - [ ]* 9.3 Property テスト: エラー時の終了コードとメッセージ形式
    - **Property 15: エラー時の終了コードとメッセージ形式**
    - **Validates: Requirements 6.7**

- [x] 10. 設定サンプルファイルの作成
  - [x] 10.1 `pr2m_config_sample.yaml` と `__main__.py` を作成する
    - `pr2m_config_sample.yaml`: 全設定項目のテンプレートをコメント付きで記載
    - `pr2m_export/__main__.py`: `python -m pr2m_export` での実行サポート
    - _Requirements: 6.8_

- [x] 11. Final Checkpoint - 全テスト通過の確認
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation
- Property tests validate universal correctness properties
- Unit tests validate specific examples and edge cases
- テスト実行コマンド（Windows）: `set PYTHONPATH=. && python -m pytest tests/`
- リンター実行: `ruff --fix . && ruff format .`
- 全モジュールの docstring・コメント・ログ出力は日本語で記述する
- エラーメッセージは「現象・原因・対処方法」の3点セットで構成する

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["2.1"] },
    { "id": 2, "tasks": ["2.2", "2.3", "2.4", "2.5", "3.1"] },
    { "id": 3, "tasks": ["3.2", "3.3", "3.4", "3.5", "5.1"] },
    { "id": 4, "tasks": ["5.2", "5.3", "6.1", "7.1"] },
    { "id": 5, "tasks": ["6.2", "6.3", "6.4", "6.5", "7.2", "7.3", "7.4", "7.5"] },
    { "id": 6, "tasks": ["9.1"] },
    { "id": 7, "tasks": ["9.2", "9.3", "10.1"] }
  ]
}
```
