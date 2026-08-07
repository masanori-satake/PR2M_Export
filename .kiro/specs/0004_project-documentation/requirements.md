# Requirements Document

## Introduction

PR2M_Export プロジェクトに対して、参照プロジェクト（C2M-Export、J2M-Export、G2M-Export）と同等品質の README.md およびプロジェクトドキュメントを作成する。ドキュメントはすべて日本語で記述し、ツールの概要・インストール方法・使い方・設定ファイルの説明・CLI引数の説明・対応サービス一覧・出力形式の説明を網羅する。

本 Spec はドキュメント作成のみを対象とし、ツール本体のコード変更は含まない。

## Glossary

- **PR2M_Export**: Pull Request to Markdown Exporter。本プロジェクトの名称
- **README**: リポジトリのルートに配置するプロジェクト概要ドキュメント
- **参照プロジェクト**: C2M-Export、J2M-Export、G2M-Export の3プロジェクト。ドキュメント構成の規範とする
- **CLI**: Command Line Interface。コマンドラインで実行するインターフェース
- **プロバイダ**: Gitサービスとの通信を担当するモジュール（Bitbucket DC, GitHub, GitHub Enterprise）
- **設定ファイル**: `pr2m_config.yaml` 形式のYAML設定ファイル

## Requirements

### Requirement 1: README.md プロジェクト概要セクション

**User Story:** As a 開発者, I want README.md にプロジェクトの目的と概要が記載されている, so that プロジェクトの用途を即座に理解できる

#### Acceptance Criteria

1. THE README SHALL プロジェクト名「PR2M_Export」とサブタイトル「Pull Request to Markdown Exporter」をドキュメント冒頭に表示する
2. THE README SHALL ツールの目的（GitサービスのPR情報をMarkdown形式でエクスポートする）を1〜2文で説明する
3. THE README SHALL 主要な機能一覧を箇条書きで列挙する
4. THE README SHALL 対応するGitサービス（Bitbucket Data Center、GitHub、GitHub Enterprise）を明記する

### Requirement 2: 対応サービス一覧セクション

**User Story:** As a 利用者, I want 対応サービスとAPIバージョンの一覧を確認できる, so that 自分の環境で使用可能かを判断できる

#### Acceptance Criteria

1. THE README SHALL 対応サービスを表形式で記載し、サービス名・API種別・バージョン・備考を含める
2. THE README SHALL Bitbucket Data Center が REST API v1 を使用することを記載する
3. THE README SHALL GitHub が REST API v3 を使用することを記載する
4. THE README SHALL GitHub Enterprise が REST API v3 を使用し、ベースURLが異なることを記載する

### Requirement 3: 動作要件セクション

**User Story:** As a 利用者, I want 実行に必要な環境条件を確認できる, so that セットアップ前に互換性を確認できる

#### Acceptance Criteria

1. THE README SHALL Python バージョン要件（3.8以上）を明記する
2. THE README SHALL ランタイム依存パッケージ（pyyaml、requests）を明記する
3. THE README SHALL 対応OS（Windows, macOS, Linux）に関して言及する

### Requirement 4: インストール方法セクション

**User Story:** As a 利用者, I want インストール手順が記載されている, so that 環境を正しくセットアップできる

#### Acceptance Criteria

1. THE README SHALL リポジトリのクローン手順を記載する
2. THE README SHALL `pip install -r requirements.txt` による依存パッケージのインストール手順を記載する
3. THE README SHALL 開発用依存パッケージのインストール手順（`requirements-dev.txt`）を記載する
4. THE README SHALL 設定ファイルのテンプレートコピー手順（`pr2m_config_sample.yaml` → `pr2m_config.yaml`）を記載する

### Requirement 5: 使い方（基本実行）セクション

**User Story:** As a 利用者, I want ツールの基本的な実行方法を確認できる, so that すぐにエクスポートを開始できる

#### Acceptance Criteria

1. THE README SHALL 基本実行コマンド（`python -m pr2m_export`）を記載する
2. THE README SHALL 設定ファイルを使用した実行例を記載する
3. THE README SHALL CLI引数のみで実行する例を記載する
4. THE README SHALL 各Gitサービスごとの実行例（Bitbucket DC、GitHub、GitHub Enterprise）を記載する

### Requirement 6: CLI引数リファレンスセクション

**User Story:** As a 利用者, I want すべてのCLI引数の説明を確認できる, so that 必要なオプションを正しく指定できる

#### Acceptance Criteria

1. THE README SHALL すべてのCLI引数を表形式で列挙し、引数名・型・デフォルト値・説明を含める
2. THE README SHALL 必須項目（base-url、token、repo）と任意項目を区別して記載する
3. THE README SHALL `--provider` オプションの有効値（github, github-enterprise, bitbucket-dc）を明記する
4. THE README SHALL `--pr-id` オプションが複数指定可能であることを記載する
5. THE README SHALL 設定の優先順位（CLI引数 > 設定ファイル > デフォルト値）を説明する

### Requirement 7: 設定ファイル説明セクション

**User Story:** As a 利用者, I want 設定ファイルの書式と全項目を確認できる, so that 設定ファイルを正しく作成・編集できる

#### Acceptance Criteria

1. THE README SHALL 設定ファイルのフォーマット（YAML）と配置場所を説明する
2. THE README SHALL 設定ファイルの検索順序（--config 指定 → カレントディレクトリの pr2m_config.yaml）を記載する
3. THE README SHALL すべての設定項目を表形式で列挙し、キー名・型・必須/任意・デフォルト値・説明を含める
4. THE README SHALL 設定ファイルの記述例（各プロバイダ向け）を記載する

### Requirement 8: 出力形式説明セクション

**User Story:** As a 利用者, I want 出力されるMarkdownファイルの形式を理解できる, so that 出力結果をAIツールなどで適切に活用できる

#### Acceptance Criteria

1. THE README SHALL 出力ファイルの配置先（デフォルト: output/）を記載する
2. THE README SHALL 出力ファイルの命名規則（{リポジトリ名}_PRs.md）を記載する
3. THE README SHALL ファイル分割時の命名規則（_2, _3 ... の付与）を記載する
4. THE README SHALL 上書き禁止時のタイムスタンプSuffix（_YYMMDD_HHMMSS）を記載する
5. THE README SHALL 出力Markdownの構造（ヘッダー、PR情報、コメント、レビューコメント、差分）を記載する

### Requirement 9: プロキシ設定説明セクション

**User Story:** As a 企業ネットワーク内の利用者, I want プロキシ設定の方法を確認できる, so that ファイアウォール環境下でツールを使用できる

#### Acceptance Criteria

1. THE README SHALL HTTP/HTTPSプロキシの設定方法（CLI引数および設定ファイル）を記載する
2. THE README SHALL プロキシURL の形式（http://proxy.example.com:8080）を例示する
3. THE README SHALL CONNECTトンネル方式であることを記載する

### Requirement 10: エラーハンドリング説明セクション

**User Story:** As a 利用者, I want エラー発生時の対処方法を確認できる, so that 問題を自力で解決できる

#### Acceptance Criteria

1. THE README SHALL エラーメッセージの構成（現象・原因・対処の3点セット）を説明する
2. THE README SHALL 代表的なエラーパターン（認証エラー、接続エラー、リポジトリ不存在）とその対処方法を記載する
3. THE README SHALL リトライ動作（5xxエラー・接続エラー時の指数バックオフ）を記載する

### Requirement 11: プロバイダ自動判定の説明

**User Story:** As a 利用者, I want プロバイダの自動判定ロジックを理解できる, so that --provider を省略しても正しく動作することを確認できる

#### Acceptance Criteria

1. THE README SHALL URL自動判定のルール（github.com → GitHub、/api/v3 → GitHub Enterprise、それ以外 → Bitbucket DC）を記載する
2. THE README SHALL `--provider` オプションによる明示指定が自動判定より優先されることを記載する

### Requirement 12: ライセンスと著作権セクション

**User Story:** As a 利用者, I want ライセンス情報を確認できる, so that 利用条件を理解できる

#### Acceptance Criteria

1. THE README SHALL ライセンス種別（MIT License）を記載する
2. THE README SHALL LICENSE ファイルへの参照を含める

### Requirement 13: ドキュメント構成の参照プロジェクト準拠

**User Story:** As a プロジェクト管理者, I want ドキュメント構成が参照プロジェクトと統一されている, so that プロジェクト群全体の一貫性を維持できる

#### Acceptance Criteria

1. THE README SHALL 参照プロジェクト（C2M-Export、J2M-Export、G2M-Export）と同等のセクション構成を持つ
2. THE README SHALL 日本語でドキュメント全体を記述する
3. THE README SHALL プロジェクト構造（ディレクトリツリー）を記載する
