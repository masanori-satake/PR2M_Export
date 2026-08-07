# Requirements Document

## Introduction

PR2M_Export は多数のPRが存在するリポジトリを処理する際、PR詳細情報の取得ループ（ステップ7）に長時間を要することがある。現状ではその間コンソールに何も表示されないため、利用者はツールがエラーで停止しているのか正常に処理中なのか判断できない。

本機能拡張では以下の2つの機能を追加する:

1. **進捗表示機能** — PR詳細取得ループにおいて、処理の進行状況（処理済み件数/全体件数、推定残り時間）をコンソールに表示する
2. **プレビューモード** — 最初の1件のPR情報のみ取得し、生成されるMarkdownをコンソール（stdout）に出力することで、設定ファイルやAPI接続が正しく構成されているかを確認できるCLIオプション

## Glossary

- **Progress_Display**: PR詳細取得ループ中に処理件数・残時間をstderrに表示する機能
- **Preview_Mode**: 最初のPR1件のみを処理し、生成Markdownをstdoutに出力して終了するCLIモード
- **CLI**: コマンドラインインターフェース。argparseベースの引数解析機構
- **PR_Detail_Loop**: cli.py ステップ7の各PR詳細情報取得ループ
- **ETA**: Estimated Time of Arrival。推定残り時間

## Requirements

### Requirement 1: 進捗表示の基本動作

**User Story:** 利用者として、PR詳細取得中にツールが正常に動作していることを確認したい。処理が進んでいるかどうかが分からない不安を解消したい。

#### Acceptance Criteria

1. WHEN PR_Detail_Loop が開始された時点で、THE Progress_Display SHALL 処理対象の総PR件数を「対象PR: M件」の形式で stderr に表示する
2. WHEN 1件のPR詳細取得が完了するたびに、THE Progress_Display SHALL 現在の処理済み件数（1始まり）と総件数を「[N/M]」形式で stderr に表示する
3. WHEN 2件目以降のPR詳細取得が完了した時点で、THE Progress_Display SHALL 経過時間から推定した残り時間を stderr に表示する
4. WHEN PR_Detail_Loop が完了した時点で、THE Progress_Display SHALL 全体の処理時間を「処理完了: X分Y秒」の形式で stderr に表示する
5. THE Progress_Display SHALL 進捗情報を stderr に出力し、stdout には一切出力しない

### Requirement 2: 進捗表示のフォーマット

**User Story:** 利用者として、進捗状況を一目で把握できるフォーマットで情報を受け取りたい。

#### Acceptance Criteria

1. THE Progress_Display SHALL 各PRの進捗行を「[N/M] PR #<PR番号> <PRタイトル（先頭30文字）> ... 残り約X分Y秒」の形式で stderr に表示する
2. WHEN PRタイトルが30文字を超える場合、THE Progress_Display SHALL タイトルを30文字で切り詰め末尾に「...」を付与する（30文字はUnicode文字単位で数える）
3. WHEN PRタイトルが30文字以下の場合、THE Progress_Display SHALL タイトルをそのまま表示し「...」を付与しない
4. WHEN 推定残り時間が60秒未満の場合、THE Progress_Display SHALL 「残り約X秒」の形式で表示する
5. WHEN 推定残り時間が60秒以上の場合、THE Progress_Display SHALL 「残り約X分Y秒」の形式で表示する
6. WHEN 1件目のPR処理完了時で推定残り時間が算出できない場合、THE Progress_Display SHALL 推定残り時間の代わりに「残り時間計算中」と表示する

### Requirement 3: プレビューモードのCLIオプション

**User Story:** 利用者として、全PR情報を取得する前に設定が正しいかを確認したい。API接続エラーやリポジトリパスの誤りを、大量のPR取得を待たずに検出したい。

#### Acceptance Criteria

1. THE CLI SHALL `--preview` オプション（store_true型、デフォルト False）を受け付ける
2. WHEN `--preview` オプションが指定された場合、THE CLI SHALL PR一覧から最初の1件のみを処理対象とする（`--pr-id` が同時に指定された場合は `--pr-id` で絞り込まれた結果の最初の1件）
3. WHEN `--preview` オプションが指定された場合、THE CLI SHALL 取得したPR情報から生成したMarkdownデータを stdout に出力する
4. WHEN `--preview` オプションが指定された場合、THE CLI SHALL ファイルへの書き込みを行わない（MarkdownWriter.write() を呼び出さない）
5. WHEN `--preview` オプションが指定された場合、THE CLI SHALL Markdown出力後に正常終了コード0で終了する
6. WHEN `--preview` オプションが指定され且つPR一覧取得やPR詳細取得でAPI/ネットワークエラーが発生した場合、THE CLI SHALL 通常モードと同一のエラーメッセージ形式（現象・原因・対処）で stderr にエラーを表示し、終了コード1で終了する

### Requirement 4: プレビューモードの出力内容

**User Story:** 利用者として、プレビュー結果を確認することで、Markdown変換の書式やAPI接続の正しさを事前に検証したい。

#### Acceptance Criteria

1. THE Preview_Mode SHALL 通常モードと同一のMarkdown変換ロジックを使用して、対象PRのMarkdownデータを生成する
2. THE Preview_Mode SHALL 生成したMarkdownデータ全体（ヘッダー、PR情報、コメント、レビューコメント、差分を含む）を UTF-8 エンコーディングで stdout に出力する
3. WHEN プレビュー対象のPR詳細取得に失敗した場合、THE Preview_Mode SHALL 通常モードと同一のエラーメッセージ形式（現象・原因・対処）で stderr にエラーを表示し、終了コード1で終了する
4. WHEN プレビューモードで処理が開始された時点で、THE Preview_Mode SHALL 「プレビューモード: 最初のPR情報を取得して表示します」のメッセージを stderr に出力する
5. IF PR一覧取得の結果が0件であった場合、THEN THE Preview_Mode SHALL プレビュー対象のPRが存在しない旨のエラーメッセージを stderr に表示し、終了コード1で終了する

### Requirement 5: プレビューモードと進捗表示の組み合わせ

**User Story:** 利用者として、プレビューモード時に不要な進捗表示が表示されないことを期待する。

#### Acceptance Criteria

1. WHEN `--preview` オプションが指定された場合、THE Progress_Display SHALL 進捗情報（ループ開始メッセージ、各PR進捗行、推定残り時間、完了メッセージを含む）を一切 stderr に出力しない
2. WHEN `--preview` オプションが指定されていない場合、THE Progress_Display SHALL PR_Detail_Loop の実行中に進捗情報を stderr に表示する
3. WHEN `--preview` オプションが指定された場合、THE Preview_Mode SHALL Requirement 4 で定義されたプレビュー開始メッセージは Progress_Display とは独立して stderr に出力する

### Requirement 6: 進捗表示の推定残り時間の算出

**User Story:** 利用者として、残り待ち時間の目安を知りたい。正確でなくてもよいが、大きくかけ離れていない推定値が欲しい。

#### Acceptance Criteria

1. THE Progress_Display SHALL PR_Detail_Loop 開始時刻からの経過時間を処理済みPR件数で除算し、1件あたりの平均処理時間を算出する
2. THE Progress_Display SHALL 平均処理時間と残りPR件数を乗じた値を秒未満切り上げで整数秒に丸め、推定残り時間として算出する
3. IF 推定残り時間が0秒以下になった場合、THEN THE Progress_Display SHALL 「まもなく完了」と表示する
