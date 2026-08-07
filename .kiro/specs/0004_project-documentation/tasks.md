# Implementation Plan: PR2M_Export プロジェクトドキュメント作成

## Overview

リポジトリルートに README.md を新規作成する。参照プロジェクト（C2M-Export、J2M-Export、G2M-Export）と同等のセクション構成で、全13要件をカバーする日本語ドキュメントを作成する。ソースコードの実装内容に基づき、CLI引数・設定ファイル・プロバイダ判定ルール等を正確に記載する。

## Tasks

- [x] 1. README.md の基本構造とプロジェクト概要セクションを作成
  - [x] 1.1 README.md をリポジトリルートに新規作成し、プロジェクト概要セクションを記述する
    - プロジェクト名「PR2M_Export」とサブタイトル「Pull Request to Markdown Exporter」をドキュメント冒頭に記載
    - ツールの目的（GitサービスのPR情報をMarkdown形式でエクスポートする）を1〜2文で記述
    - 主要な機能一覧を箇条書きで列挙（複数プロバイダ対応、コメント・差分取得、分割出力、プロキシ対応等）
    - 対応Gitサービス（Bitbucket Data Center、GitHub、GitHub Enterprise）を明記
    - _Requirements: 1.1, 1.2, 1.3, 1.4_

  - [x] 1.2 対応サービス一覧セクションを追加する
    - 表形式でサービス名・API種別・バージョン・備考を記載
    - Bitbucket Data Center: REST API v1（オンプレミス版）
    - GitHub: REST API v3（github.com）
    - GitHub Enterprise: REST API v3（ベースURLが異なる）
    - _Requirements: 2.1, 2.2, 2.3, 2.4_

  - [x] 1.3 動作要件セクションを追加する
    - Python 3.8以上を明記
    - ランタイム依存パッケージ（pyyaml、requests）を明記
    - 対応OS（Windows, macOS, Linux）に言及
    - _Requirements: 3.1, 3.2, 3.3_

- [x] 2. インストール方法と基本的な使い方セクションを作成
  - [x] 2.1 インストール方法セクションを追加する
    - リポジトリのクローン手順（`git clone`）
    - `pip install -r requirements.txt` による依存パッケージインストール
    - 開発用依存パッケージ（`pip install -r requirements-dev.txt`）のインストール手順
    - 設定ファイルテンプレートのコピー手順（`pr2m_config_sample.yaml` → `pr2m_config.yaml`）
    - _Requirements: 4.1, 4.2, 4.3, 4.4_

  - [x] 2.2 使い方（基本実行）セクションを追加する
    - 基本実行コマンド `python -m pr2m_export` を記載
    - 設定ファイルを使用した実行例
    - CLI引数のみで実行する例
    - 各Gitサービスごとの実行例（Bitbucket DC、GitHub、GitHub Enterprise）
    - _Requirements: 5.1, 5.2, 5.3, 5.4_

- [x] 3. CLI引数リファレンスと設定ファイル説明セクションを作成
  - [x] 3.1 CLI引数リファレンスセクションを追加する
    - `cli.py` の `_parse_args()` に基づき、全CLI引数を表形式で列挙（引数名・型・デフォルト値・説明）
    - 必須項目（base-url、token、repo）と任意項目を区別
    - `--provider` の有効値（github, github-enterprise, bitbucket-dc）を明記
    - `--pr-id` が複数指定可能であることを記載
    - 設定の優先順位（CLI引数 > 設定ファイル > デフォルト値）を説明
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5_

  - [x] 3.2 設定ファイル説明セクションを追加する
    - YAML形式であること、配置場所の説明
    - 検索順序（--config 指定 → カレントディレクトリの pr2m_config.yaml）
    - 全設定項目を表形式で列挙（キー名・型・必須/任意・デフォルト値・説明）
    - 各プロバイダ向けの設定ファイル記述例
    - _Requirements: 7.1, 7.2, 7.3, 7.4_

- [x] 4. 出力形式・プロキシ・エラーハンドリングセクションを作成
  - [x] 4.1 出力形式説明セクションを追加する
    - 出力先ディレクトリ（デフォルト: output/）
    - 命名規則: `{リポジトリ名}_PRs.md`
    - 分割時: `_2`, `_3` ... の付与
    - 上書き禁止時: `_YYMMDD_HHMMSS` のタイムスタンプSuffix
    - 出力Markdownの構造（ヘッダー、PR情報、コメント、レビューコメント、差分）
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5_

  - [x] 4.2 プロキシ設定セクションを追加する
    - HTTP/HTTPSプロキシの設定方法（CLI引数 `--proxy` および設定ファイルの `proxy` キー）
    - プロキシURLの形式例
    - CONNECTトンネル方式であることを記載
    - _Requirements: 9.1, 9.2, 9.3_

  - [x] 4.3 エラーハンドリングセクションを追加する
    - エラーメッセージの構成（現象・原因・対処の3点セット）を説明
    - 代表的なエラーパターンと対処方法を表形式で記載（401, 403, 404, 接続エラー, 5xx）
    - リトライ動作（5xx・接続エラー時の指数バックオフ、最大リトライ回数）を記載
    - _Requirements: 10.1, 10.2, 10.3_

- [x] 5. プロバイダ自動判定・プロジェクト構造・ライセンスセクションを作成
  - [x] 5.1 プロバイダ自動判定セクションを追加する
    - URL自動判定ルール: github.com → GitHub、/api/v3（github.com以外） → GitHub Enterprise、それ以外 → Bitbucket DC
    - `--provider` による明示指定が自動判定より優先されることを記載
    - _Requirements: 11.1, 11.2_

  - [x] 5.2 プロジェクト構造セクションを追加する
    - ディレクトリツリーを記載（pr2m_export/, tests/, 設定ファイル群）
    - 各モジュールの簡潔な説明
    - _Requirements: 13.3_

  - [x] 5.3 ライセンスセクションを追加する
    - MIT License であることを明記
    - LICENSE ファイルへの参照を含める
    - _Requirements: 12.1, 12.2_

- [x] 6. 最終確認チェックポイント
  - [x] 6.1 README.md の全体レビューと整合性確認
    - 全13要件のセクションが存在することを確認
    - CLI引数の表が `cli.py` の `_parse_args()` と一致することを確認
    - 設定ファイル項目が `pr2m_config_sample.yaml` と一致することを確認
    - プロバイダ自動判定ルールが `_detect_provider_by_url()` と一致することを確認
    - 日本語でドキュメント全体が記述されていることを確認
    - 参照プロジェクトと同等のセクション構成であることを確認
    - Markdownの構文が正しいことを確認
    - _Requirements: 13.1, 13.2_

- [x] 7. Checkpoint - 最終確認
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- 本specはドキュメント作成のみであり、コード変更は含まない
- PBT（Property-Based Testing）は適用対象外（テスト対象がドキュメントであるため）
- テスト関連のオプショナルタスクは設定しない（テスト対象がコードではないため）
- 各タスクはソースコード（cli.py, config.py, markdown_writer.py, http_client.py）を読み取って正確な情報を記載する
- チェックポイントでは設計書のレビューチェックリストに基づいて検証する

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2", "1.3"] },
    { "id": 2, "tasks": ["2.1", "2.2"] },
    { "id": 3, "tasks": ["3.1", "3.2"] },
    { "id": 4, "tasks": ["4.1", "4.2", "4.3"] },
    { "id": 5, "tasks": ["5.1", "5.2", "5.3"] },
    { "id": 6, "tasks": ["6.1"] }
  ]
}
```
