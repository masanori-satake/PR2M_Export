# Requirements Document

## Introduction

PR2M_Export に GitHub Enterprise（オンプレミス版）用プロバイダを追加し、CLI のプロバイダ選択ロジックをハイブリッド方式（明示指定 + URL自動判定）に再設計する。GitHubEnterpriseProvider は GitHubProvider を継承し、ベースURL構築ロジックのみをオーバーライドする最小差分の実装とする。

## Glossary

- **GitHubEnterpriseProvider**: GitHub Enterprise REST API v3 を使用してPR情報を取得するプロバイダモジュール。GitHubProvider を継承し、ベースURL構築のみ変更する
- **GitHubProvider**: GitHub（github.com）用プロバイダ。GitHubEnterpriseProvider の親クラス
- **CLI**: コマンドラインインターフェース。引数解析、設定読み込み、プロバイダ選択、取得〜出力の全体フロー制御を担当する
- **Config**: YAML設定ファイルとCLI引数をマージする設定管理モジュール
- **provider フィールド**: プロバイダを明示指定するための設定項目。値は `github`、`github-enterprise`、`bitbucket-dc` のいずれか
- **URL自動判定**: base_url のパターンに基づいてプロバイダを自動選択するロジック
- **ハイブリッド方式**: provider フィールドによる明示指定と URL自動判定を併用するプロバイダ選択方式

## Requirements

### Requirement 1: GitHubEnterpriseProvider の実装

**User Story:** 開発者として、GitHub Enterprise（オンプレミス版）のリポジトリからPR情報を取得したい。これにより社内 GitHub Enterprise サーバーのPR情報もMarkdownにエクスポートできる。

#### Acceptance Criteria

1. THE GitHubEnterpriseProvider SHALL GitHubProvider を継承し、ベースURL構築ロジックのみをオーバーライドする
2. WHEN `base_url` が指定された場合、THE GitHubEnterpriseProvider SHALL その値をそのまま API ベースURLとして使用する（例: `https://github.example.com/api/v3`）
3. THE GitHubEnterpriseProvider SHALL GitHubProvider から継承した PR一覧取得、PR詳細取得、コメント取得、レビューコメント取得、差分取得の全機能を提供する
4. THE GitHubEnterpriseProvider SHALL Bearer トークンによる認証を GitHubProvider と同一方式で実行する
5. THE GitHubEnterpriseProvider SHALL Link ヘッダーベースのページネーションを GitHubProvider と同一方式で処理する
6. THE GitHubEnterpriseProvider SHALL Rate Limit 対応を GitHubProvider と同一方式で処理する
7. THE GitHubEnterpriseProvider SHALL `--repo` オプションの値を `{owner}/{repo}` 形式として解釈する（GitHubProvider と同一形式）

### Requirement 2: プロバイダ選択のハイブリッド方式

**User Story:** 開発者として、プロバイダを明示指定することも、URL パターンによる自動判定に任せることもできるようにしたい。これにより柔軟かつ直感的にプロバイダを指定できる。

#### Acceptance Criteria

1. WHEN `provider` フィールドに `github` が指定された場合、THE CLI SHALL GitHubProvider を選択する
2. WHEN `provider` フィールドに `github-enterprise` が指定された場合、THE CLI SHALL GitHubEnterpriseProvider を選択する
3. WHEN `provider` フィールドに `bitbucket-dc` が指定された場合、THE CLI SHALL BitbucketDCProvider を選択する
4. WHEN `provider` フィールドが未指定の場合、THE CLI SHALL base_url パターンによる自動判定を実行する
5. WHEN `provider` フィールドが指定された場合、THE CLI SHALL URL自動判定を実行せずに指定されたプロバイダを使用する
6. IF `provider` フィールドに `github`、`github-enterprise`、`bitbucket-dc` 以外の値が指定された場合、THEN THE CLI SHALL 「現象: 不明なプロバイダが指定されました」「原因: provider に指定できる値は github, github-enterprise, bitbucket-dc のいずれかです」「対処: --provider オプションまたは設定ファイルの provider 値を修正してください」のエラーメッセージを表示して終了する

### Requirement 3: URL自動判定ロジック

**User Story:** 開発者として、provider フィールドを省略しても base_url から適切なプロバイダが選択されるようにしたい。これにより既存の設定ファイルとの後方互換性を維持できる。

#### Acceptance Criteria

1. WHEN `provider` フィールドが未指定かつ `base_url` に "github.com" が含まれる場合、THE CLI SHALL GitHubProvider を選択する
2. WHEN `provider` フィールドが未指定かつ `base_url` に "/api/v3" が含まれるが "github.com" が含まれない場合、THE CLI SHALL GitHubEnterpriseProvider を選択する
3. WHEN `provider` フィールドが未指定かつ `base_url` が上記いずれの条件にも該当しない場合、THE CLI SHALL BitbucketDCProvider を選択する

### Requirement 4: --provider CLI オプションの追加

**User Story:** 開発者として、コマンドライン引数でプロバイダを明示指定したい。これにより設定ファイルを変更せずに異なるプロバイダを利用できる。

#### Acceptance Criteria

1. THE CLI SHALL `--provider` オプションを受け付け、値を設定のマージ対象に含める
2. THE Config SHALL 設定ファイル（pr2m_config.yaml）の `provider` フィールドを読み込み対象とする
3. WHEN `--provider` CLI引数と設定ファイルの `provider` フィールドの両方が指定された場合、THE Config SHALL CLI引数の値を優先する（既存の優先順位ルール: CLI引数 > 設定ファイル > デフォルト）
4. WHEN `--provider` オプションが省略され設定ファイルにも `provider` フィールドがない場合、THE Config SHALL provider を未指定（None）として扱い、URL自動判定にフォールバックする

### Requirement 5: GitHub Enterprise のベースURL構築

**User Story:** 開発者として、GitHub Enterprise のAPIエンドポイントに正しくアクセスしたい。これにより社内サーバーのPR情報を正確に取得できる。

#### Acceptance Criteria

1. THE GitHubEnterpriseProvider SHALL `base_url`（例: `https://github.example.com/api/v3`）に続けて `/repos/{owner}/{repo}/pulls` 形式でエンドポイントURLを構築する
2. THE GitHubEnterpriseProvider SHALL GitHubProvider が使用する `https://api.github.com` の代わりに、指定された `base_url` を直接使用する
3. WHEN `base_url` 末尾にスラッシュが含まれる場合、THE GitHubEnterpriseProvider SHALL スラッシュを除去してからエンドポイントURLを構築する

### Requirement 6: エラーハンドリング

**User Story:** 開発者として、GitHub Enterprise 固有のエラー発生時に原因と対処法が明確に示されてほしい。これにより問題の迅速な解決が可能になる。

#### Acceptance Criteria

1. THE GitHubEnterpriseProvider SHALL すべてのエラーメッセージ、コメント、docstring、ログ出力を日本語で記述する
2. IF GitHub Enterprise API からエラーレスポンスを受信した場合、THEN THE GitHubEnterpriseProvider SHALL GitHubProvider から継承したエラーハンドリング（「現象・原因・対処方法」の3点セット形式）を適用する
3. IF `--repo` の値が `{owner}/{repo}` 形式でない場合、THEN THE GitHubEnterpriseProvider SHALL GitHubProvider から継承したバリデーションエラーを表示して終了する

### Requirement 7: 後方互換性

**User Story:** 開発者として、既存の Bitbucket DC および GitHub 向け設定が変更なしで動作し続けることを保証したい。これにより既存ユーザーの設定ファイルが壊れない。

#### Acceptance Criteria

1. WHEN `provider` フィールドが未指定かつ `base_url` に "github.com" が含まれる場合、THE CLI SHALL 既存の GitHubProvider 選択動作を維持する
2. WHEN `provider` フィールドが未指定かつ `base_url` が "github.com" も "/api/v3" も含まない場合、THE CLI SHALL 既存の BitbucketDCProvider 選択動作を維持する
3. THE CLI SHALL `--provider` オプションが省略された場合に既存の動作（URL自動判定）を変更しない
