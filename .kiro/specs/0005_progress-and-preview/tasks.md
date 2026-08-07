# Implementation Plan: 進捗表示とプレビューモード

## Overview

PR詳細取得ループに進捗表示機能を追加し、`--preview` オプションによるプレビューモードを実装する。新規モジュール `progress.py` を作成し、`cli.py` のメインフローを通常モード/プレビューモードに分岐させる。

## Tasks

- [x] 1. ProgressDisplay モジュールの作成
  - [x] 1.1 `pr2m_export/progress.py` に ProgressDisplay クラスを実装する
    - `__init__(total, stream)` で総件数と出力先ストリーム（デフォルト stderr）を受け取る
    - `start()` で「対象PR: {total}件」を stderr に出力する
    - `update(current, pr_id, pr_title)` で進捗行を出力する（1件目は「残り時間計算中」、2件目以降はETA表示）
    - `finish()` で「処理完了: X分Y秒」を出力する
    - `truncate_title(title, max_len=30)` 静的メソッドでタイトル切り詰め（Unicode文字単位）
    - `format_eta(elapsed, completed, remaining)` 静的メソッドで推定残り時間文字列を生成
    - `format_duration(seconds)` 静的メソッドで秒数を「X分Y秒」形式に変換
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 6.1, 6.2, 6.3_

  - [x] 1.2 `tests/test_progress.py` に ProgressDisplay のユニットテストを作成する
    - `start()` の出力メッセージ検証
    - `update()` の1件目「残り時間計算中」表示検証
    - `update()` の2件目以降 ETA 表示検証
    - `finish()` の処理完了メッセージ検証
    - ETA 0秒以下で「まもなく完了」表示検証
    - `time.time()` をモックして決定的にテスト
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 2.6, 6.3_

  - [x] 1.3 `tests/test_progress_properties.py` にプロパティベーステストを作成する
    - **Property 1: タイトル切り詰めの正確性**
    - **Validates: Requirements 2.2, 2.3**

  - [x] 1.4 `tests/test_progress_properties.py` に format_duration のプロパティテストを追加する
    - **Property 2: 推定残り時間のフォーマット**
    - **Validates: Requirements 2.4, 2.5**

  - [x] 1.5 `tests/test_progress_properties.py` に format_eta のプロパティテストを追加する
    - **Property 3: ETA算出の正確性**
    - **Validates: Requirements 6.1, 6.2**

  - [x] 1.6 `tests/test_progress_properties.py` に進捗行フォーマットのプロパティテストを追加する
    - **Property 4: 進捗行フォーマットの整合性**
    - **Validates: Requirements 1.2, 2.1**

- [x] 2. Checkpoint - 進捗表示モジュールの検証
  - Ensure all tests pass, ask the user if questions arise.

- [x] 3. CLI にプレビューモードを追加する
  - [x] 3.1 `pr2m_export/cli.py` の `_parse_args()` に `--preview` オプションを追加する
    - `store_true` 型、デフォルト `False`
    - ヘルプ文: 「最初のPR情報のみ取得しプレビュー表示」
    - _Requirements: 3.1_

  - [x] 3.2 `pr2m_export/cli.py` に `_run_preview()` 関数を実装する
    - 「プレビューモード: 最初のPR情報を取得して表示します」を stderr に出力
    - PR一覧が0件の場合は `_error_exit()` で終了コード1
    - PR一覧の最初の1件のみ詳細取得（detail, comments, review_comments, diff）
    - `MarkdownWriter._format_pr()` を使用してMarkdown生成
    - ヘッダー + PR Markdown を stdout に出力
    - ファイルへの書き込みは行わない
    - エラー処理は通常モードと同一形式
    - _Requirements: 3.2, 3.3, 3.4, 3.5, 3.6, 4.1, 4.2, 4.3, 4.4, 4.5_

  - [x] 3.3 `tests/test_cli.py` にプレビューモードのユニットテストを追加する
    - `--preview` 引数の解析テスト
    - プレビューモード正常系（stdout に Markdown 出力、ファイル書き込みなし）
    - プレビューモード PR 0件でエラー終了
    - プレビューモード API エラー時のエラー形式確認
    - プレビュー開始メッセージが stderr に出力される
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 4.4, 4.5_

- [x] 4. CLI に通常モードの進捗表示を統合する
  - [x] 4.1 `pr2m_export/cli.py` に `_run_normal()` 関数を実装し、既存のステップ7〜10を移行する
    - `ProgressDisplay` を生成して `start()` を呼び出す
    - PR詳細取得ループ内で各PR完了時に `progress.update()` を呼び出す
    - ループ完了後に `progress.finish()` を呼び出す
    - MarkdownWriter による書き込みとステップ8〜10はそのまま維持
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 5.2_

  - [x] 4.2 `pr2m_export/cli.py` の `main()` を修正し、`--preview` フラグによるフロー分岐を実装する
    - `config.get("preview", False)` で分岐
    - プレビューモード: `_run_preview()` を呼び出す
    - 通常モード: `_run_normal()` を呼び出す
    - 既存のステップ7以降のインラインコードを削除し、新関数に委譲する
    - _Requirements: 3.2, 5.1, 5.2, 5.3_

  - [x] 4.3 `tests/test_cli.py` に通常モード進捗表示の統合テストを追加する
    - 進捗メッセージが stderr に出力されることを確認
    - stdout に進捗情報が混入しないことを確認
    - _Requirements: 1.5, 5.2_

- [x] 5. Checkpoint - CLI統合の検証
  - Ensure all tests pass, ask the user if questions arise.

- [x] 6. プレビューモードと進捗表示の組み合わせ検証
  - [x] 6.1 `tests/test_cli_properties.py` にプレビューモードの I/O 分離プロパティテストを追加する
    - **Property 5: 進捗出力はstderrのみ**
    - **Validates: Requirements 1.5**

  - [x] 6.2 `tests/test_cli_properties.py` にプレビューモード1件制限のプロパティテストを追加する
    - **Property 6: プレビューモードは1件のみ処理**
    - **Validates: Requirements 3.2**

  - [x] 6.3 `tests/test_cli_properties.py` にプレビューモード Markdown 一致のプロパティテストを追加する
    - **Property 7: プレビューモードは通常モードと同一のMarkdownを生成**
    - **Validates: Requirements 4.1**

  - [x] 6.4 `tests/test_cli_properties.py` にプレビューモード進捗抑制のプロパティテストを追加する
    - **Property 8: プレビューモードは進捗表示を抑制**
    - **Validates: Requirements 5.1**

- [x] 7. Final checkpoint - 全テスト通過確認
  - Ensure all tests pass, ask the user if questions arise.

- [x] 8. ドキュメント更新 — 進捗表示とプレビューモードの反映
  - [x] 8.1 `README.md` の「主な機能」セクションに進捗表示とプレビューモードの説明を追加する
    - 「PR詳細取得中の進捗表示（処理件数・推定残り時間）」を追加
    - 「`--preview` オプションによるプレビューモード（最初の1件のみ取得して確認）」を追加
    - _Requirements: 1.1, 3.1_

  - [x] 8.2 `README.md` の「CLI引数リファレンス」任意項目テーブルに `--preview` オプションを追加する
    - `--preview` | フラグ | False | 最初のPR情報のみ取得しプレビュー表示
    - _Requirements: 3.1_

  - [x] 8.3 `README.md` にプレビューモードの使用例を追加する
    - 「使い方」セクション内にプレビューモードの実行例を記載
    - `python -m pr2m_export --preview` の基本例を追加
    - プレビューモードの出力先（stdout）とファイル非書き込みの説明を含める
    - _Requirements: 3.1, 3.3, 3.4, 4.2_

  - [x] 8.4 `README.md` の「プロジェクト構造」セクションに `progress.py` を追加する
    - `pr2m_export/` ディレクトリツリーに `progress.py` を追記
    - 「モジュール説明」テーブルに `progress.py` の行（進捗表示ロジック）を追加
    - _Requirements: 1.1_

  - [x] 8.5 `.kiro/steering/structure.md` のプロジェクト構造ツリーとモジュール責務テーブルを更新する
    - ディレクトリツリーに `progress.py` を追加
    - モジュール責務テーブルに `progress.py`（PR詳細取得ループの進捗表示管理）を追加
    - `tests/` セクションに `test_progress.py`、`test_progress_properties.py`、`test_cli_properties.py` を追加
    - _Requirements: 1.1, 1.2_

  - [x] 8.6 `.kiro/steering/product.md` の「主な機能」リストに進捗表示とプレビューモードを追加する
    - 「PR詳細取得中の進捗表示（処理件数・推定残り時間の stderr 出力）」を追加
    - 「`--preview` オプションによるプレビューモード（1件のみ取得し stdout にMarkdown出力）」を追加
    - _Requirements: 1.1, 3.1_

- [x] 9. Final checkpoint - ドキュメント整合性確認
  - Ensure all documentation updates are consistent, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation
- Property tests validate universal correctness properties from the design document
- Unit tests validate specific examples and edge cases
- `time.time()` は `unittest.mock.patch` で固定値を注入し、ETA計算の決定性を確保する
- `ProgressDisplay` の出力テストには `io.StringIO` をモックストリームとして注入する
- テスト実行: `set PYTHONPATH=. && python -m pytest tests/`
- リント: `ruff --fix` + `ruff format`

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2", "1.3", "1.4", "1.5", "1.6", "3.1"] },
    { "id": 2, "tasks": ["3.2", "4.1"] },
    { "id": 3, "tasks": ["3.3", "4.2"] },
    { "id": 4, "tasks": ["4.3", "6.1", "6.2", "6.3", "6.4"] },
    { "id": 5, "tasks": ["8.1", "8.2", "8.3", "8.4", "8.5", "8.6"] }
  ]
}
```
