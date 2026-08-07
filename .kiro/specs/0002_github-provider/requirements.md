# Requirements Document

## Introduction

PR2M_Export に GitHub（github.com）用プロバイダを追加する。既存の BaseProvider インターフェースに準拠し、GitHub REST API v3 を使用して Pull Request 情報（タイトル、説明、コメント、レビューコメント、差分）を取得する機能を実現する。

## Glossary

- **GitHubProvider**: GitHub REST API v3 を使用してPR情報を取得するプロバイダモジュール。BaseProvider を継承する
- **HttpClient**: HTTP通信を担当するクライアントクラス。Bearer認証、プロキシ対応、リトライ機構を提供する
- **CLI**: コマンドラインインターフェース。引数解析、設定読み込み、プロバイダ選択、取得〜出力の全体フロー制御を担当する
- **BaseProvider**: 全Gitサービスプロバイダ共通のインターフェースを定義する抽象基底クラス
- **Rate Limit**: GitHub API の利用制限。単位時間あたりのリクエスト数上限を超過した場合に 403 レスポンスが返される
- **Link ヘッダー**: GitHub API がページネーション情報を返すためのHTTPレスポンスヘッダー。rel="next" の URL で次ページを判定する
- **共通ステータス語彙**: PR2M_Export プロジェクト全体で統一するPRステータス表現（merged, open, closed）

## Requirements

### Requirement 1: PR一覧取得

**User Story:** 開発者として、GitHub リポジトリの PR 一覧をステータス指定で取得したい。これにより対象PRを効率的に絞り込める。

#### Acceptance Criteria

1. WHEN `--state` に "merged" が指定された場合、THE GitHubProvider SHALL GitHub API に `state=closed` でリクエストし、レスポンスの `merged_at` フィールドが null でない PR のみを返す
2. WHEN `--state` に "open" が指定された場合、THE GitHubProvider SHALL GitHub API に `state=open` でリクエストし、取得した PR をすべて返す
3. WHEN `--state` に "closed" が指定された場合、THE GitHubProvider SHALL GitHub API に `state=closed` でリクエストし、`merged_at` フィールドが null の PR のみを返す
4. WHEN レスポンスの Link ヘッダーに `rel="next"` が含まれる場合、THE GitHubProvider SHALL 次ページの URL にリクエストし、全ページのデータを結合して返す
5. WHEN `--pr-id` が指定された場合、THE GitHubProvider SHALL 指定された PR 番号の詳細を個別 API で取得して返す

### Requirement 2: PR詳細情報取得

**User Story:** 開発者として、特定の PR の詳細情報（タイトル、説明、ステータス、作成者、作成日時）を取得したい。これにより PR の内容を Markdown に正確に反映できる。

#### Acceptance Criteria

1. WHEN PR番号が指定された場合、THE GitHubProvider SHALL `GET /repos/{owner}/{repo}/pulls/{pull_number}` エンドポイントからPR詳細を取得する
2. THE GitHubProvider SHALL APIレスポンスから id、title、body（description）、state、merged_at、user.login（author）、created_at を抽出し、共通ステータス語彙に変換した辞書を返す
3. WHEN APIレスポンスの `state` が "closed" かつ `merged_at` が null でない場合、THE GitHubProvider SHALL ステータスを "merged" として返す

### Requirement 3: PRコメント取得

**User Story:** 開発者として、PR 全体に対するコメント（Issue Comments）を取得したい。これによりディスカッション内容を Markdown に含められる。

#### Acceptance Criteria

1. WHEN PR番号が指定された場合、THE GitHubProvider SHALL `GET /repos/{owner}/{repo}/issues/{issue_number}/comments` エンドポイントからコメント一覧を取得する
2. THE GitHubProvider SHALL 各コメントから author（user.login）、text（body）、created_date（created_at）を抽出した辞書リストを返す
3. WHEN コメントが複数ページにわたる場合、THE GitHubProvider SHALL Link ヘッダーを使用して全ページを取得する

### Requirement 4: レビューコメント取得

**User Story:** 開発者として、コードの特定行に対するレビューコメントを取得したい。これによりコードレビューの詳細を Markdown に含められる。

#### Acceptance Criteria

1. WHEN PR番号が指定された場合、THE GitHubProvider SHALL `GET /repos/{owner}/{repo}/pulls/{pull_number}/comments` エンドポイントからレビューコメント一覧を取得する
2. THE GitHubProvider SHALL 各レビューコメントから author（user.login）、text（body）、file_path（path）、line（line または original_line）、created_date（created_at）を抽出した辞書リストを返す
3. WHEN レビューコメントが複数ページにわたる場合、THE GitHubProvider SHALL Link ヘッダーを使用して全ページを取得する

### Requirement 5: PR差分取得

**User Story:** 開発者として、PR の差分（diff）をテキスト形式で取得したい。これにより変更内容を Markdown に含められる。

#### Acceptance Criteria

1. WHEN PR番号が指定された場合、THE GitHubProvider SHALL `GET /repos/{owner}/{repo}/pulls/{pull_number}` エンドポイントに `Accept: application/vnd.github.diff` ヘッダーを付与してリクエストし、差分テキストを返す
2. THE GitHubProvider SHALL HttpClient の get_text メソッドにカスタム headers パラメータを渡して差分取得リクエストを送信する

### Requirement 6: HttpClient のカスタムヘッダー対応

**User Story:** 開発者として、HttpClient の get/get_text メソッドにリクエスト単位でカスタムヘッダーを指定したい。これにより GitHub API の Accept ヘッダー指定に対応できる。

#### Acceptance Criteria

1. THE HttpClient の get メソッド SHALL オプションの `headers` パラメータを受け付け、指定された場合はセッションヘッダーに追加してリクエストを送信する
2. THE HttpClient の get_text メソッド SHALL オプションの `headers` パラメータを受け付け、指定された場合はセッションヘッダーに追加してリクエストを送信する
3. WHEN `headers` パラメータが省略された場合、THE HttpClient SHALL 既存の動作（セッションヘッダーのみ使用）を維持する

### Requirement 7: Rate Limit 対応

**User Story:** 開発者として、GitHub API の Rate Limit に自動対応してほしい。これにより制限超過時に手動で再実行する必要がなくなる。

#### Acceptance Criteria

1. WHEN GitHub API から 403 レスポンスを受信し、`X-RateLimit-Remaining` ヘッダーの値が "0" の場合、THE GitHubProvider SHALL `X-RateLimit-Reset` ヘッダーの UNIX タイムスタンプまで待機した後にリクエストをリトライする
2. WHEN Rate Limit による待機が発生する場合、THE GitHubProvider SHALL 待機開始時に待機時間を含む情報メッセージを標準エラー出力に表示する
3. WHEN 403 レスポンスを受信したが `X-RateLimit-Remaining` が "0" でない場合、THE HttpClient SHALL 既存の 4xx エラー処理（リトライなしでエラー報告）を適用する

### Requirement 8: プロバイダ自動選択

**User Story:** 開発者として、base_url に基づいてプロバイダが自動的に選択されてほしい。これにより明示的なプロバイダ指定が不要になる。

#### Acceptance Criteria

1. WHEN `base_url` に "github.com" が含まれる場合、THE CLI SHALL GitHubProvider を選択する
2. WHEN `base_url` に "github.com" が含まれない場合、THE CLI SHALL 既存のプロバイダ選択ロジック（BitbucketDCProvider）を維持する

### Requirement 9: リポジトリパス形式

**User Story:** 開発者として、GitHub の標準的なリポジトリ指定形式（owner/repo）を使用したい。これにより直感的にリポジトリを指定できる。

#### Acceptance Criteria

1. THE GitHubProvider SHALL `--repo` オプションの値を `{owner}/{repo}` 形式として解釈し、API エンドポイント URL の構築に使用する
2. IF `--repo` の値が `{owner}/{repo}` 形式でない場合、THEN THE GitHubProvider SHALL 「現象: リポジトリパスの形式が不正です」「原因: {owner}/{repo} 形式で指定する必要があります」「対処: --repo オプションの値を owner/repo 形式に修正してください」のエラーメッセージを表示して終了する

### Requirement 10: エラーハンドリング

**User Story:** 開発者として、エラー発生時に原因と対処法が明確に示されてほしい。これにより問題の迅速な解決が可能になる。

#### Acceptance Criteria

1. IF GitHub API からエラーレスポンスを受信した場合、THEN THE GitHubProvider SHALL 「現象・原因・対処方法」の3点セット形式でエラーメッセージを標準エラー出力に表示する
2. IF ネットワーク接続エラーが発生した場合、THEN THE HttpClient SHALL 既存の指数バックオフリトライを適用する
3. THE GitHubProvider SHALL すべてのエラーメッセージ、コメント、docstring、ログ出力を日本語で記述する
