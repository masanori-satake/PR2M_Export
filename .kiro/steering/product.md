# PR2M-Export プロダクト概要

Pull Request to Markdown Exporter。Gitサービスのリポジトリから PR（プルリクエスト）情報をコメント等を含めて取得し、AI で利活用できる Markdown 形式の文書に変換するローカル CLI ツール。

## 主な機能

- Bitbucket Data Center の REST API によるPR情報取得
- GitHub（一般用）の REST API によるPR情報取得
- GitHub Enterprise の REST API によるPR情報取得
- PRのタイトル・説明・コメント・レビューコメント・差分情報を Markdown に変換
- 複数PRの情報を単一（またはサイズ上限ごとの複数）ファイルに結合出力
- HTTP/HTTPS Proxy (CONNECTトンネル) 対応
- 出力ファイルサイズ制限機能（1ファイルあたりの上限および実行全体の上限）
- `pr2m_config.yaml` による柔軟な設定管理
- PR詳細取得中の進捗表示（処理件数・推定残り時間の stderr 出力）
- `--preview` オプションによるプレビューモード（1件のみ取得し stdout にMarkdown出力）

## 対象Gitサービス

| サービス | API | 備考 |
|----------|-----|------|
| Bitbucket Data Center | REST API v1 | オンプレミス版 |
| GitHub | REST API v3 | github.com |
| GitHub Enterprise | REST API v3 | オンプレミス版 |

## 参照プロジェクト

C2M-Export、J2M-Export、および G2M-Export のアーキテクチャパターンとファイル命名規則に従う。

## コミュニケーション

すべてのコミュニケーション（コメント、PR、docstring、ログ出力）は日本語で行う。
