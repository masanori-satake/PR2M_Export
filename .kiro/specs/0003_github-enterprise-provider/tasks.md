# Implementation Plan: GitHub Enterprise Provider

## Overview

GitHub Enterprise プロバイダの追加と、CLI プロバイダ選択ロジックのハイブリッド方式（明示指定 + URL自動判定）への再設計を実装する。GitHubEnterpriseProvider は GitHubProvider を継承し最小差分で実現する。タスクは少なめに構成し、既存テスト（Bitbucket DC, GitHub）が引き続きパスすることを各チェックポイントで確認する。

## Tasks

- [ ] 1. GitHubEnterpriseProvider の新規作成
  - [ ] 1.1 `pr2m_export/providers/github_enterprise.py` を新規作成する
    - GitHubProvider を継承し、`__init__` で `super().__init__()` を呼ぶだけの最小実装
    - base_url を固定値に変換せずそのまま使用する（GitHubProvider との唯一の差異は CLI 側の渡し方）
    - docstring を日本語で記述
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 5.1, 5.2, 5.3_

  - [ ] 1.2 `pr2m_export/providers/__init__.py` に GitHubEnterpriseProvider のエクスポートを追加する
    - `from pr2m_export.providers.github_enterprise import GitHubEnterpriseProvider` を追加
    - `__all__` に追加
    - _Requirements: 1.1_

- [ ] 2. CLI プロバイダ選択ロジックのハイブリッド方式への再設計
  - [ ] 2.1 `pr2m_export/cli.py` に `--provider` オプションを追加する
    - argparse に `--provider` 引数を追加（type=str, default=None）
    - help: "プロバイダ種別（github, github-enterprise, bitbucket-dc）"
    - _Requirements: 4.1, 4.2, 4.3, 4.4_

  - [ ] 2.2 `pr2m_export/cli.py` の `_select_provider` をハイブリッド方式に再設計する
    - `_VALID_PROVIDERS` 定数を定義
    - `_select_provider`: provider 明示指定時は `_create_provider_by_name` を呼び出し、未指定時は `_detect_provider_by_url` を呼び出す
    - `_create_provider_by_name`: 有効な provider 名に基づきインスタンスを生成。不正値は「現象・原因・対処」エラーで SystemExit
    - `_detect_provider_by_url`: "github.com" → GitHubProvider、"/api/v3" → GitHubEnterpriseProvider、それ以外 → BitbucketDCProvider
    - GitHubProvider の base_url は "https://api.github.com" 固定
    - GitHubEnterpriseProvider の base_url はユーザー指定値をそのまま渡す
    - import 文に GitHubProvider, GitHubEnterpriseProvider を追加
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 3.1, 3.2, 3.3, 7.1, 7.2, 7.3_

- [ ] 3. Checkpoint - 基本動作確認
  - Ensure all tests pass, ask the user if questions arise.
  - 既存テスト（test_bitbucket_dc.py, test_github.py, test_cli.py）が引き続きパスすることを確認する

- [ ] 4. テスト作成
  - [ ] 4.1 `tests/test_providers/test_github_enterprise.py` を新規作成する
    - GitHubEnterpriseProvider が GitHubProvider を継承していることを isinstance で確認
    - base_url 末尾スラッシュの正規化を検証
    - 親クラスから継承したメソッド（list_pull_requests 等）が存在することを確認
    - _validate_repo の動作が GitHubProvider と同一であることを検証
    - _Requirements: 1.1, 1.2, 1.3, 5.1, 5.2, 5.3, 6.2, 6.3_

  - [ ] 4.2 `tests/test_cli.py` にプロバイダ選択ハイブリッド方式のテストを追加する
    - provider="github" 明示指定 → GitHubProvider を検証
    - provider="github-enterprise" 明示指定 → GitHubEnterpriseProvider を検証
    - provider="bitbucket-dc" 明示指定 → BitbucketDCProvider を検証
    - 不正な provider 値 → SystemExit を検証
    - provider 未指定 + base_url に "github.com" → GitHubProvider を検証
    - provider 未指定 + base_url に "/api/v3" → GitHubEnterpriseProvider を検証
    - provider 未指定 + それ以外 → BitbucketDCProvider を検証
    - provider 明示指定が URL自動判定より優先されることを検証
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 3.1, 3.2, 3.3, 7.1, 7.2, 7.3_

  - [ ]* 4.3 プロパティテスト: エンドポイントURL構築の正確性
    - **Property 1: エンドポイントURL構築の正確性**
    - ランダムな base_url（末尾スラッシュ有無）と有効な {owner}/{repo} 形式の組合せで、構築されるURLにダブルスラッシュが含まれないことを検証
    - **Validates: Requirements 1.2, 5.1, 5.2, 5.3**

  - [ ]* 4.4 プロパティテスト: URL自動判定の網羅性と相互排他性
    - **Property 2: URL自動判定の網羅性と相互排他性**
    - ランダムなURL文字列に対して `_detect_provider_by_url` が必ず3つのうち正確に1つのプロバイダを選択することを検証
    - **Validates: Requirements 3.1, 3.2, 3.3, 7.1, 7.2**

  - [ ]* 4.5 プロパティテスト: provider 明示指定の優先性
    - **Property 3: provider 明示指定の優先性**
    - 有効な provider 名と任意の base_url の組合せで、常に provider 名に対応するクラスが返ることを検証
    - **Validates: Requirements 2.1, 2.2, 2.3, 2.5**

  - [ ]* 4.6 プロパティテスト: 不正 provider 値の拒否
    - **Property 4: 不正 provider 値の拒否**
    - 有効値セット以外の非 None 文字列で SystemExit が発生することを検証
    - **Validates: Requirements 2.6**

- [ ] 5. 設定サンプルファイルの更新と最終確認
  - [ ] 5.1 `pr2m_config_sample.yaml` に `provider` フィールドを追加する
    - GitHub Enterprise 向けの設定例をコメント付きで追加
    - provider フィールドの説明と有効値をコメントで記載
    - _Requirements: 4.2_

  - [ ] 5.2 `pr2m_export/config.py` で `provider` フィールドの読み込み対応を確認・追加する
    - CLI 引数 `--provider` の値が設定辞書にマージされることを確認
    - 設定ファイルの `provider` フィールドが読み込まれることを確認
    - CLI 引数 > 設定ファイル の優先順位が適用されることを確認
    - _Requirements: 4.1, 4.2, 4.3, 4.4_

- [ ] 6. Final checkpoint - 全テスト通過確認
  - Ensure all tests pass, ask the user if questions arise.
  - 既存テスト（test_bitbucket_dc.py, test_github.py, test_http_client.py, test_markdown_writer.py）が全てパスすることを確認する

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- GitHubEnterpriseProvider は GitHubProvider を継承し、メソッドのオーバーライドは不要（最小差分）
- 既存テストが引き続きパスすることを各チェックポイントで確認する
- Property tests は hypothesis ライブラリを使用する
- エラーメッセージは全て「現象・原因・対処方法」の3点セット形式とする
- docstring・コメント・ログ出力は全て日本語で記述する
- GitHubProvider（0002 Spec）が実装済みであることが前提

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "1.2"] },
    { "id": 1, "tasks": ["2.1"] },
    { "id": 2, "tasks": ["2.2"] },
    { "id": 3, "tasks": ["4.1", "4.2", "5.1", "5.2"] },
    { "id": 4, "tasks": ["4.3", "4.4", "4.5", "4.6"] }
  ]
}
```
