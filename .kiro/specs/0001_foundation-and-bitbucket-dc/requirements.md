# Requirements Document

## Introduction

PR2M_Export プロジェクトの基盤モジュールと Bitbucket Data Center プロバイダを実装する。HTTP通信、設定管理、プロバイダ抽象化、Bitbucket DC からのPR情報取得、Markdown生成・出力、CLIエントリポイントの6つのモジュールで構成される初期リリース機能。

## Glossary

- **CLI**: コマンドラインインターフェース。`pr2m_export.cli` モジュールとして実装されるエントリポイント
- **HTTPクライアント**: `pr2m_export.http_client` モジュール。requests ベースのHTTP通信を担当する
- **設定マネージャ**: `pr2m_export.config` モジュール。YAML設定ファイルの読み込みとCLI引数のマージを担当する
- **プロバイダ基底クラス**: `pr2m_export.providers.base` モジュール。全プロバイダ共通のインターフェースを定義する抽象基底クラス
- **Bitbucket DCプロバイダ**: `pr2m_export.providers.bitbucket_dc` モジュール。Bitbucket Data Center REST API v1 を使用してPR情報を取得する
- **Markdownライター**: `pr2m_export.markdown_writer` モジュール。PR情報からMarkdown文字列を生成しファイルに書き出す
- **設定ファイル**: `pr2m_config.yaml` 形式のYAMLファイル。実行時の各種パラメータを定義する
- **Bearer トークン**: REST API 認証に使用するアクセストークン
- **指数バックオフ**: リトライ間隔を指数的に増加させるリトライ戦略
- **Suffix**: 上書き禁止時にファイル名末尾に付与されるタイムスタンプ（例: `_260503_160502`）
- **Index**: ファイルサイズ制限により分割された場合に付与される連番（`_2`, `_3` ...）
- **結合出力**: 複数PRの情報を1つのMarkdownファイルにまとめて出力すること
- **分割出力**: サイズ制限に達した場合にファイルを分割して出力する仕組み
- **PRステータス**: Open, Merged, Declined のいずれかの状態

## Requirements

### Requirement 1: HTTP通信

**User Story:** As a 開発者, I want 信頼性のあるHTTP通信モジュールを使用したい, so that プロキシ環境下でもAPI通信が安定して行える

#### Acceptance Criteria

1. THE HTTPクライアント SHALL requests ライブラリを使用してHTTP GET リクエストを送信する
2. WHERE --proxy オプションが指定されている場合, THE HTTPクライアント SHALL 指定されたプロキシURL経由でHTTP/HTTPS CONNECTトンネルを確立して通信する
3. THE HTTPクライアント SHALL Authorization ヘッダーに Bearer トークンを設定してリクエストを送信する
4. WHEN HTTPリクエストが 5xx ステータスコードまたは接続エラーで失敗した場合, THE HTTPクライアント SHALL 指数バックオフ方式でリトライを実行する
5. THE HTTPクライアント SHALL 最大リトライ回数を設定ファイルから読み込んで適用する
6. WHEN 最大リトライ回数に達しても成功しない場合, THE HTTPクライアント SHALL 現象・原因・対処方法を含むエラーメッセージを出力して処理を終了する
7. WHEN HTTPリクエストが 4xx ステータスコードで失敗した場合, THE HTTPクライアント SHALL リトライせずに現象・原因・対処方法を含むエラーメッセージを出力する

### Requirement 2: 設定管理

**User Story:** As a ユーザー, I want YAML設定ファイルとCLI引数で柔軟に設定を管理したい, so that 環境ごとに異なる設定を簡単に切り替えられる

#### Acceptance Criteria

1. THE 設定マネージャ SHALL pr2m_config.yaml 形式のYAML設定ファイルを読み込む
2. WHEN --config オプションが指定されている場合, THE 設定マネージャ SHALL 指定されたパスの設定ファイルを読み込む
3. WHEN --config オプションが未指定の場合, THE 設定マネージャ SHALL カレントディレクトリの pr2m_config.yaml を検索して読み込む
4. IF 設定ファイルが見つからない場合, THEN THE 設定マネージャ SHALL CLI引数とデフォルト値のみで動作する
5. THE 設定マネージャ SHALL CLI引数、設定ファイル値、ハードコードのデフォルトの優先順位（CLI引数 > 設定ファイル > デフォルト）でマージした設定を返す
6. IF 設定ファイルのYAML構文が不正な場合, THEN THE 設定マネージャ SHALL 現象・原因・対処方法を含むエラーメッセージを出力して処理を終了する
7. IF 必須項目（base-url, token, repo）が解決できない場合, THEN THE 設定マネージャ SHALL 不足している項目名を含むエラーメッセージを出力して処理を終了する

### Requirement 3: プロバイダ基底クラス

**User Story:** As a 開発者, I want 共通のプロバイダインターフェースを定義したい, so that 新しいGitサービスの追加が容易にできる

#### Acceptance Criteria

1. THE プロバイダ基底クラス SHALL PR一覧を取得するメソッドのインターフェースを定義する
2. THE プロバイダ基底クラス SHALL 特定PRの詳細情報（タイトル、説明、ステータス、作成者）を取得するメソッドのインターフェースを定義する
3. THE プロバイダ基底クラス SHALL 特定PRのコメント一覧を取得するメソッドのインターフェースを定義する
4. THE プロバイダ基底クラス SHALL 特定PRのレビューコメント一覧を取得するメソッドのインターフェースを定義する
5. THE プロバイダ基底クラス SHALL 特定PRの差分情報を取得するメソッドのインターフェースを定義する
6. THE プロバイダ基底クラス SHALL 抽象基底クラスとして実装され、サブクラスに全メソッドの実装を強制する

### Requirement 4: Bitbucket Data Center プロバイダ

**User Story:** As a ユーザー, I want Bitbucket Data Center のPR情報を取得したい, so that オンプレミス環境のPR情報をMarkdownとしてエクスポートできる

#### Acceptance Criteria

1. THE Bitbucket DCプロバイダ SHALL プロバイダ基底クラスを継承して実装する
2. THE Bitbucket DCプロバイダ SHALL Bitbucket Data Center REST API v1 を使用してPR情報を取得する
3. WHEN --state オプションが指定されている場合, THE Bitbucket DCプロバイダ SHALL 指定されたステータスのPRのみを取得する
4. WHEN --state オプションが未指定の場合, THE Bitbucket DCプロバイダ SHALL Merged ステータスのPRのみを取得する
5. WHEN --pr-id オプションが指定されている場合, THE Bitbucket DCプロバイダ SHALL 指定されたPR番号のPR情報のみを取得する
6. WHEN --pr-id オプションが複数指定されている場合, THE Bitbucket DCプロバイダ SHALL 指定された全てのPR番号のPR情報を取得する
7. THE Bitbucket DCプロバイダ SHALL PRのタイトル、説明、コメント、レビューコメント、差分情報を取得する
8. WHEN APIレスポンスがページネーションされている場合, THE Bitbucket DCプロバイダ SHALL 全ページのデータを取得する
9. IF APIリクエストが失敗した場合, THEN THE Bitbucket DCプロバイダ SHALL HTTPクライアントのリトライ機構を利用して再試行する

### Requirement 5: Markdown生成・出力

**User Story:** As a ユーザー, I want PR情報をMarkdownファイルとして出力したい, so that AI で利活用できる形式でPR情報を保存できる

#### Acceptance Criteria

1. THE Markdownライター SHALL PR情報（タイトル、説明、コメント、レビューコメント、差分情報）をMarkdown文字列に変換する
2. THE Markdownライター SHALL 複数PRの情報を1つのMarkdownファイルに結合して出力する
3. WHEN --max-mb オプションが指定されている場合, THE Markdownライター SHALL 1ファイルあたりの出力サイズが指定値（MB）を超えた時点でファイルを分割する
4. WHEN ファイルが分割される場合, THE Markdownライター SHALL 2番目以降のファイルに連番 Index（_2, _3 ...）を付与する
5. WHEN --stop-threshold-mb オプションが指定されている場合, THE Markdownライター SHALL 実行全体の累計出力サイズが指定値（MB）を超えた時点でエクスポートを停止する
6. THE Markdownライター SHALL --output-dir で指定されたディレクトリにファイルを書き出す
7. WHEN --output-dir が未指定の場合, THE Markdownライター SHALL output/ ディレクトリにファイルを書き出す
8. WHEN --overwrite オプションが未指定で出力先に同名ファイルが存在する場合, THE Markdownライター SHALL ファイル名末尾にタイムスタンプ Suffix（形式: _YYMMDD_HHMMSS）を付与して出力する
9. WHEN --overwrite オプションが指定されている場合, THE Markdownライター SHALL 既存ファイルを上書きして出力する

### Requirement 6: CLIエントリポイント

**User Story:** As a ユーザー, I want コマンドラインからPR情報のエクスポートを実行したい, so that 簡単な操作でPR情報をMarkdownに変換できる

#### Acceptance Criteria

1. THE CLI SHALL argparse を使用して以下の引数を解析する: --config, --base-url, --token, --repo, --output-dir, --max-mb, --stop-threshold-mb, --proxy, --overwrite, --state, --pr-id
2. THE CLI SHALL 設定マネージャを使用して設定ファイルとCLI引数をマージした設定を取得する
3. THE CLI SHALL --base-url の値に基づいて適切なプロバイダを選択する
4. THE CLI SHALL 選択されたプロバイダを使用してPR情報を取得する
5. THE CLI SHALL 取得したPR情報をMarkdownライターに渡してファイル出力を実行する
6. WHEN エクスポートが正常に完了した場合, THE CLI SHALL 出力ファイルのパスと件数を含む完了メッセージを表示する
7. IF 処理中に回復不能なエラーが発生した場合, THEN THE CLI SHALL 現象・原因・対処方法を含むエラーメッセージを標準エラー出力に表示して終了コード1で終了する
8. THE CLI SHALL `python -m pr2m_export.cli` コマンドで実行可能である
