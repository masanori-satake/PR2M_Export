# OKF v0.3 対応表（PR2M_Export）

PR2M_Export の出力項目と [Open Knowledge Format (OKF) v0.3](https://raw.githubusercontent.com/open-knowledge-format/open-knowledge-format/main/SPEC.md)
のフロントマター項目との対応をまとめる。

## 出力モード

| モード | 指定方法 | 出力 |
| --- | --- | --- |
| 従来形式（既定） | `--output-format markdown` / 設定 `output_format: "markdown"` | 複数PRを結合した Markdown ファイル（従来どおり） |
| OKF形式 | `--output-format okf` / 設定 `output_format: "okf"` | OKF v0.3 バンドル（`index.md` + PRごとに1ファイル） |

既定は従来形式であり、指定しない場合の出力は変わらない。

## バンドル構成

OKF形式では、出力先ディレクトリ配下に専用サブディレクトリを作り、そこを束ルートとする。

```text
{output_dir}/
└── {リポジトリ名}_PRs_okf/     ← 束ルート
    ├── index.md                 ← バンドルメタデータ + PR一覧への相対リンク
    ├── pr-{PR番号}.md           ← PRごとの概念文書
    └── ...
```

- リポジトリ名の危険文字（`\ / : * ? " < > |`）は従来形式と同じく `_` に置換する。
- `--overwrite` を指定せず同名バンドルが既にある場合は、従来形式と同じ
  タイムスタンプSuffix付きの別バンドル（`{リポジトリ名}_PRs_okf_YYMMDD_HHMMSS/`）を作る。
  `index.md` は OKF の予約名のため、ファイル名自体にはSuffixを付けない。
- `--overwrite` 指定時は同じバンドルへ上書きする。今回の対象でなくなった
  概念文書ファイルは削除しないため、不要になった場合は手で片付けること。
- 同じPR番号が複数回現れた場合は `pr-{番号}-2.md` のように連番を付けて衝突を避ける。
- PRが0件の場合は従来形式と同じくファイルを作らない。

### index.md（束ルート）

| フロントマター | 値 |
| --- | --- |
| `okf_version` | `"0.3"`（文字列として引用符付き） |
| `title` | `{リポジトリ名} Pull Requests` |
| `description` | `{リポジトリ名} のプルリクエスト {件数} 件を収録した OKF v0.3 バンドル。` |

本文は `# Pull Requests` 見出しの下に、各PR概念文書への相対リンクを
`* [PR #{番号}: {タイトル}](pr-{番号}.md) - {要約}` の形で並べる。
要約が無いPRは ` - {要約}` を省略する。

## PR概念文書のフロントマター対応表

| OKFキー | 値 | 元データ | 備考 |
| --- | --- | --- | --- |
| `type` | `Pull Request` | 固定値 | OKFの必須項目 |
| `title` | PRタイトル | `title` | 空の場合は省略 |
| `description` | PR説明の要約（1行） | `description` の最初の非空行 | 空白を畳み、200文字を超える場合は切り詰める。空の場合は省略 |
| `resource` | PRのWeb URL | GitHub: `html_url` / Bitbucket DC: `links.self[0].href`（`links.html.href` 形式にも対応） | 取得できない場合は省略 |
| `tags` | ラベル名の一覧 | GitHub: `labels[].name` | 重複は除去。空の場合は省略 |
| `sources` | `[{id, resource, title, last_modified}]` | `id` は `pr-{番号}`、`resource` はPRのWeb URL、`title` はPRタイトル、`last_modified` は更新日時 | URLが取得できない場合は `sources` 自体を省略（`resource` は必須のため）。更新日時が RFC 3339 形式でない場合は `last_modified` のみ省略 |
| `generated` | `{by: "process:pr2m-export", at: 出力時刻}` | 出力時刻（UTC、RFC 3339） | バンドル内の全概念文書で同じ時刻 |
| `x-pr2m-number` | PR番号 | `id` | 拡張キー |
| `x-pr2m-state` | PR状態（正規化済み） | `state` | 下記の状態正規化表を参照。空の場合は省略 |
| `x-pr2m-author` | 作成者 | `author` | 空の場合は省略 |
| `x-pr2m-created-at` | 作成日時 | `created_date` | 空の場合は省略 |
| `x-pr2m-updated-at` | 更新日時 | GitHub: `updated_at` / Bitbucket DC: `updatedDate` | 取得できない場合は省略 |
| `x-pr2m-merged-at` | マージ日時 | GitHub: `merged_at` / Bitbucket DC: `closedDate`（`MERGED` の場合のみ） | マージされていない・取得できない場合は省略 |
| `x-pr2m-repository` | リポジトリ | GitHub系: `{owner}/{repo}` / Bitbucket DC: `projects/{projectKey}/repos/{repoSlug}` | |
| `x-pr2m-provider` | プロバイダ識別名 | `github` / `github_enterprise` / `bitbucket_dc` | |

本文は従来形式のPR整形（見出し・ステータス・作成者・作成日・説明・コメント・
レビューコメント・差分）を再利用し、PR間セパレータを除いたもの。
本文のステータス表記も `x-pr2m-state` と同じ正規化語彙にそろえ、
URLが取得できた場合はメタ情報に `URL` 行を追加する。

## 書かない項目（捏造・混同の回避）

| OKFキー | 扱い | 理由 |
| --- | --- | --- |
| `status` | 省略 | OKFの `status` は知識のライフサイクル（`draft` / `stable` / `deprecated`）であり、PR状態ではない。PR状態は `x-pr2m-state` に置く |
| `verified` | 省略 | 検証イベントの実績が無いため捏造しない |
| `stale_after` | 省略 | 鮮度期限の根拠が無いため捏造しない |
| `superseded_by` | 省略 | 置き換え先の概念が無い |

## PR状態の正規化

プロバイダ間で表記が異なるPR状態を、OKF側では小文字の共通語彙にそろえる。
従来形式の出力は従来どおり生の表記のまま変わらない。

| プロバイダの表記 | `x-pr2m-state` |
| --- | --- |
| `open` / `OPEN` | `open` |
| `merged` / `MERGED` | `merged` |
| `closed` / `CLOSED` | `closed` |
| `declined` / `DECLINED` | `declined` |
| その他 | 小文字化してそのまま |

## プロバイダ別 取得可否

| 項目 | GitHub | GitHub Enterprise | Bitbucket DC |
| --- | --- | --- | --- |
| PRのWeb URL（`resource` / `sources`） | ○ `html_url` | ○ `html_url` | ○ `links.self[0].href`（応答に含まれる場合） |
| 更新日時（`x-pr2m-updated-at` / `last_modified`） | ○ `updated_at` | ○ `updated_at` | ○ `updatedDate` |
| マージ日時（`x-pr2m-merged-at`） | ○ `merged_at` | ○ `merged_at` | △ `closedDate`（`MERGED` の場合のみ。却下時も入るため） |
| ラベル（`tags`） | ○ `labels[].name` | ○ `labels[].name` | × ラベル相当の項目が無い（応答に `labels` が含まれる場合のみ拾う） |

取得できない項目は欠落として扱い、対応するフロントマターキーを省略する。

## サイズ上限・プレビューの扱い

| 機能 | OKF形式での扱い |
| --- | --- |
| `--max-mb`（1ファイルあたり上限） | 適用しない。PRごとに1ファイルであり、概念文書を分割しないため |
| `--stop-threshold-mb`（累計上限） | 適用する。概念文書の累計バイト数が上限に達したら次のPRから打ち切り、`index.md` には出力済みPRだけを載せる |
| `--preview` | 追随する。最初のPRの概念文書（フロントマター＋本文）だけを標準出力に表示し、`index.md` は含めない |
