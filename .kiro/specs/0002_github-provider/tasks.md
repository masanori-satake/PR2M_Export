# Implementation Plan: GitHub Provider

## Overview

GitHub（github.com）用プロバイダを PR2M_Export に追加する実装計画。HttpClient の拡張（headers パラメータ追加、get_response メソッド追加）→ GitHubProvider 新規作成 → CLI プロバイダ選択更新 の順序で段階的に実装し、各ステップでテストを含める。

## Tasks

- [ ] 1. HttpClient のカスタムヘッダー対応拡張
  - [ ] 1.1 `http_client.py` の `get` メソッドと `get_text` メソッドにオプション `headers` パラメータを追加する
    - `get(self, url, params=None, headers=None)` のシグネチャに変更
    - `get_text(self, url, params=None, headers=None)` のシグネチャに変更
    - `self._session.get(url, params=params, headers=headers)` に headers を渡す
    - headers=None の場合は既存動作を維持（後方互換性を保証）
    - _Requirements: 6.1, 6.2, 6.3_

  - [ ] 1.2 `http_client.py` に `get_response` メソッドを新規追加する
    - 5xx/接続エラーは指数バックオフでリトライ
    - 4xx は Response オブジェクトをそのまま返却（呼び出し元で Rate Limit 判定するため）
    - シグネチャ: `get_response(self, url, params=None, headers=None) -> requests.Response`
    - _Requirements: 7.1, 7.3_

  - [ ]* 1.3 HttpClient 拡張のテストを `tests/test_http_client.py` に追加する
    - headers パラメータが正しくリクエストに反映されることを検証
    - headers=None の場合に既存動作が維持されることを検証
    - get_response が 4xx で Response オブジェクトを返すことを検証
    - get_response が 5xx でリトライすることを検証
    - 既存テストが引き続きパスすることを確認
    - _Requirements: 6.1, 6.2, 6.3, 7.3_

- [ ] 2. Checkpoint - HttpClient 拡張の確認
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 3. GitHubProvider の基盤実装
  - [ ] 3.1 `pr2m_export/providers/github.py` を新規作成し、GitHubProvider クラスの骨格を実装する
    - BaseProvider を継承
    - `__init__` メソッド: http_client, base_url, repo, state, pr_ids を受け取る
    - `_validate_repo`: {owner}/{repo} 形式を検証し、不正時は「現象・原因・対処」エラーで SystemExit
    - `_STATE_MAP` 定数定義
    - `_map_status`: state/merged_at から共通ステータス（"open", "merged", "closed"）を返す
    - _Requirements: 9.1, 9.2, 2.3_

  - [ ] 3.2 `_parse_link_header` と `_paginate` メソッドを実装する
    - `_parse_link_header`: Link ヘッダーから rel="next" の URL を正規表現で抽出
    - `_paginate`: get_response を使用した Link ヘッダーベースのページネーション
    - Rate Limit 検出（403 + X-RateLimit-Remaining=0）時は `_handle_rate_limit` を呼び出してリトライ
    - per_page=100 をデフォルトパラメータとして設定
    - _Requirements: 1.4, 3.3, 4.3, 7.1, 7.2_

  - [ ] 3.3 `_handle_rate_limit` メソッドを実装する
    - X-RateLimit-Reset ヘッダーの UNIX タイムスタンプまで待機
    - 待機開始時に情報メッセージを stderr に出力
    - _Requirements: 7.1, 7.2_

  - [ ] 3.4 データ抽出ヘルパーメソッドを実装する
    - `_extract_pr_info`: API レスポンスから id, title, description, state, author, created_date を抽出
    - `_extract_comment`: コメントレスポンスから author, text, created_date を抽出
    - `_extract_review_comment`: レビューコメントから author, text, file_path, line, created_date を抽出
    - body が null → 空文字列、line/original_line 両方なし → 0、user が null → 空文字列
    - _Requirements: 2.2, 3.2, 4.2_

- [ ] 4. GitHubProvider の API メソッド実装
  - [ ] 4.1 `list_pull_requests` メソッドを実装する
    - state に応じた API パラメータ設定（merged → state=closed で取得後 merged_at でフィルタ）
    - pr_ids が指定されている場合は個別取得
    - `_paginate` を使用した全件取得
    - `_extract_pr_info` で正規化
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5_

  - [ ] 4.2 `get_pull_request_detail` メソッドを実装する
    - `GET /repos/{owner}/{repo}/pulls/{pull_number}` を呼び出し
    - `_extract_pr_info` で正規化して返却
    - _Requirements: 2.1, 2.2, 2.3_

  - [ ] 4.3 `get_comments` メソッドを実装する
    - `GET /repos/{owner}/{repo}/issues/{issue_number}/comments` を呼び出し
    - `_paginate` で全ページ取得
    - `_extract_comment` で正規化
    - _Requirements: 3.1, 3.2, 3.3_

  - [ ] 4.4 `get_review_comments` メソッドを実装する
    - `GET /repos/{owner}/{repo}/pulls/{pull_number}/comments` を呼び出し
    - `_paginate` で全ページ取得
    - `_extract_review_comment` で正規化
    - _Requirements: 4.1, 4.2, 4.3_

  - [ ] 4.5 `get_diff` メソッドを実装する
    - `Accept: application/vnd.github.diff` ヘッダーを付与
    - HttpClient の `get_text` に headers パラメータを渡して差分テキスト取得
    - _Requirements: 5.1, 5.2_

- [ ] 5. GitHubProvider のテスト作成
  - [ ]* 5.1 `tests/test_providers/test_github.py` を新規作成し、基本単体テストを実装する
    - `_validate_repo` の正常ケース・不正形式ケースをテスト
    - `_map_status` の全パターン（open, merged, closed）をテスト
    - `_parse_link_header` の正常・空・不正ケースをテスト
    - `_extract_pr_info` の正常・body=null ケースをテスト
    - `_extract_comment` の正常ケースをテスト
    - `_extract_review_comment` の line/original_line フォールバックをテスト
    - _Requirements: 2.2, 2.3, 3.2, 4.2, 9.1, 9.2_

  - [ ]* 5.2 GitHubProvider の API メソッドテスト（モック使用）を実装する
    - `list_pull_requests`: state フィルタリング、ページネーション、pr_ids 個別取得をテスト
    - `get_pull_request_detail`: 正常レスポンスからの詳細取得をテスト
    - `get_comments`: コメント一覧取得・ページネーションをテスト
    - `get_review_comments`: レビューコメント一覧取得をテスト
    - `get_diff`: Accept ヘッダー付きリクエストをテスト
    - `_handle_rate_limit`: time.sleep モックで待機動作を検証
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 2.1, 3.1, 4.1, 5.1, 7.1, 7.2_

  - [ ]* 5.3 プロパティテスト: ステータスマッピングの正確性
    - **Property 1: ステータスマッピングの正確性**
    - ランダムな state ("open"/"closed") と merged_at (None/非null文字列) の組合せで `_map_status` の返り値を検証
    - **Validates: Requirements 1.1, 1.3, 2.3**

  - [ ]* 5.4 プロパティテスト: PR詳細抽出の完全性
    - **Property 3: PR詳細抽出の完全性**
    - ランダムな GitHub PR API レスポンス辞書に対して `_extract_pr_info` が必ず全キーを含む辞書を返すことを検証
    - **Validates: Requirements 2.2**

  - [ ]* 5.5 プロパティテスト: レビューコメント抽出と行番号フォールバック
    - **Property 5: レビューコメント抽出と行番号フォールバック**
    - ランダムな line/original_line の組合せに対して `_extract_review_comment` が正しいフォールバック結果を返すことを検証
    - **Validates: Requirements 4.2**

- [ ] 6. Checkpoint - GitHubProvider テスト確認
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 7. CLI プロバイダ選択ロジック更新
  - [ ] 7.1 `pr2m_export/cli.py` の `_select_provider` を更新する
    - `from pr2m_export.providers.github import GitHubProvider` を追加
    - base_url に "github.com" を含む場合は GitHubProvider を生成して返す
    - GitHubProvider の base_url は "https://api.github.com" 固定で渡す
    - "github.com" を含まない場合は既存の BitbucketDCProvider をそのまま使用
    - _Requirements: 8.1, 8.2_

  - [ ] 7.2 `pr2m_export/providers/__init__.py` に GitHubProvider のエクスポートを追加する
    - `from pr2m_export.providers.github import GitHubProvider` を追加
    - _Requirements: 8.1_

  - [ ]* 7.3 CLI プロバイダ選択のテストを `tests/test_cli.py` に追加する
    - base_url に "github.com" が含まれる場合に GitHubProvider が選択されることを検証
    - base_url に "github.com" が含まれない場合に BitbucketDCProvider が選択されることを検証
    - "github.example.com" が BitbucketDCProvider になることを検証（部分一致の確認）
    - _Requirements: 8.1, 8.2_

- [ ] 8. Final checkpoint - 全テスト通過確認
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- 既存テスト（test_http_client.py, test_bitbucket_dc.py）が引き続きパスすることを各チェックポイントで確認する
- HttpClient の headers パラメータ追加は後方互換（デフォルト None）のため既存コードへの影響なし
- Property tests は hypothesis ライブラリを使用する
- エラーメッセージは全て「現象・原因・対処方法」の3点セット形式とする
- docstring・コメント・ログ出力は全て日本語で記述する

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "1.2"] },
    { "id": 1, "tasks": ["1.3"] },
    { "id": 2, "tasks": ["3.1"] },
    { "id": 3, "tasks": ["3.2", "3.3", "3.4"] },
    { "id": 4, "tasks": ["4.1", "4.2", "4.3", "4.4", "4.5"] },
    { "id": 5, "tasks": ["5.1", "5.2", "5.3", "5.4", "5.5"] },
    { "id": 6, "tasks": ["7.1", "7.2"] },
    { "id": 7, "tasks": ["7.3"] }
  ]
}
```
