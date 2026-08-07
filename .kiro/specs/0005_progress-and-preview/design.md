# Design Document: 進捗表示とプレビューモード

## Overview

PR2M_Export の CLI に2つの機能を追加する:

1. **進捗表示（Progress Display）** — PR詳細取得ループ（ステップ7）の実行中に、処理済み件数・推定残り時間を stderr に表示し、利用者が処理状況を把握できるようにする
2. **プレビューモード（Preview Mode）** — `--preview` オプションにより最初の1件のPRのみ取得・Markdown変換し、stdout に出力して終了する。ファイル書き込みは行わない

両機能は独立して動作し、プレビューモード時は進捗表示を抑制する。

## Architecture

### High-Level Design

```mermaid
graph TD
    A[cli.py main] --> B{--preview?}
    B -->|Yes| C[Preview Flow]
    B -->|No| D[Normal Flow with Progress]
    
    C --> C1[PR一覧取得]
    C1 --> C2[最初の1件のPR詳細取得]
    C2 --> C3[_format_pr でMarkdown生成]
    C3 --> C4[stdout に出力]
    
    D --> D1[PR一覧取得]
    D1 --> D2[ProgressDisplay 開始]
    D2 --> D3[PR詳細取得ループ]
    D3 --> D4[ProgressDisplay 更新]
    D4 --> D3
    D3 --> D5[ProgressDisplay 完了]
    D5 --> D6[MarkdownWriter.write]
```

### Low-Level Design

新規モジュール `progress.py` を `pr2m_export/` パッケージ内に追加し、進捗表示ロジックをカプセル化する。`cli.py` の `main()` 関数を修正して進捗表示とプレビューモードのフロー分岐を追加する。

```mermaid
classDiagram
    class ProgressDisplay {
        -_total: int
        -_start_time: float
        -_stream: TextIO
        +__init__(total: int, stream: TextIO)
        +start() void
        +update(current: int, pr_id: int, pr_title: str) void
        +finish() void
        +format_eta(elapsed: float, completed: int, remaining: int) str
        +truncate_title(title: str, max_len: int) str
        +format_duration(seconds: int) str
    }
    
    class CLI {
        +main() void
        +_parse_args() Namespace
        -_run_preview(provider, config) void
        -_run_normal(provider, config) void
    }
    
    CLI --> ProgressDisplay : uses
    CLI --> MarkdownWriter : uses
```

## Components and Interfaces

### 1. `pr2m_export/progress.py` — 新規モジュール

進捗表示の責務を担う。ステートフルなクラスとして設計し、ループの各イテレーションで `update()` を呼び出す。

```python
class ProgressDisplay:
    """PR詳細取得ループの進捗表示を管理するクラス。"""

    def __init__(self, total: int, stream: TextIO = sys.stderr) -> None:
        """初期化。

        Args:
            total: 処理対象の総PR件数
            stream: 出力先ストリーム（デフォルト: stderr）
        """

    def start(self) -> None:
        """ループ開始メッセージを出力する。
        
        出力: 「対象PR: {total}件」
        """

    def update(self, current: int, pr_id: int, pr_title: str) -> None:
        """1件のPR処理完了時に進捗行を出力する。

        Args:
            current: 現在の処理済み件数（1始まり）
            pr_id: PR番号
            pr_title: PRタイトル
        
        出力形式: 「[N/M] PR #<id> <title> ... 残り約X分Y秒」
        1件目のみ「残り時間計算中」を表示する。
        """

    def finish(self) -> None:
        """ループ完了メッセージを出力する。
        
        出力: 「処理完了: X分Y秒」
        """

    @staticmethod
    def truncate_title(title: str, max_len: int = 30) -> str:
        """タイトルを指定文字数で切り詰める。

        Unicode文字単位で数え、超過時は「...」を付与する。
        30文字以下の場合はそのまま返す。
        """

    @staticmethod
    def format_eta(elapsed: float, completed: int, remaining: int) -> str:
        """推定残り時間を文字列に変換する。

        算出式: ceil((elapsed / completed) * remaining)
        - 0秒以下 → 「まもなく完了」
        - 1〜59秒 → 「残り約X秒」
        - 60秒以上 → 「残り約X分Y秒」
        """

    @staticmethod
    def format_duration(seconds: int) -> str:
        """秒数を「X分Y秒」形式に変換する。

        - 60秒未満 → 「X秒」
        - 60秒以上 → 「X分Y秒」
        """
```

### 2. `pr2m_export/cli.py` — 修正

#### 引数解析の変更

`_parse_args()` に `--preview` オプション（`store_true`、デフォルト `False`）を追加する。

#### フロー制御の変更

`main()` 内のステップ7以降を、`--preview` フラグに応じて分岐する:

- **プレビューモード**: PR一覧の最初の1件のみ詳細取得 → `MarkdownWriter._format_pr()` で Markdown 生成 → stdout に出力 → 終了
- **通常モード**: `ProgressDisplay` を生成し、ループ内で `update()` を呼び出す

```python
def main() -> None:
    # ... ステップ1〜6は既存のまま ...
    
    # 6.5 プレビューモード分岐
    is_preview = config.get("preview", False)
    
    if is_preview:
        _run_preview(provider, config, pr_list)
    else:
        _run_normal(provider, config, pr_list)


def _run_preview(
    provider: BaseProvider,
    config: Dict[str, Any],
    pr_list: List[Dict[str, Any]],
) -> None:
    """プレビューモードの実行。"""
    print(
        "プレビューモード: 最初のPR情報を取得して表示します",
        file=sys.stderr,
    )
    
    if not pr_list:
        _error_exit(
            phenomenon="プレビュー対象のPRが存在しません",
            cause="PR一覧の取得結果が0件です",
            remediation="--state や --pr-id の指定を確認してください",
        )
    
    # 最初の1件のみ処理
    target_pr = pr_list[0]
    pr_id = target_pr["id"]
    
    # PR詳細取得（エラー処理は通常モードと同一）
    try:
        detail = provider.get_pull_request_detail(pr_id)
        comments = provider.get_comments(pr_id)
        review_comments = provider.get_review_comments(pr_id)
        diff = provider.get_diff(pr_id)
    except SystemExit:
        raise
    except Exception as exc:
        _error_exit(
            phenomenon=f"PR #{pr_id} の詳細情報取得に失敗しました",
            cause=str(exc),
            remediation="ネットワーク接続とAPI権限を確認してください",
        )
    
    # Markdown生成（通常モードと同一ロジック）
    complete_pr = {
        "id": detail["id"],
        "title": detail["title"],
        "description": detail["description"],
        "state": detail["state"],
        "author": detail["author"],
        "created_date": detail["created_date"],
        "comments": comments,
        "review_comments": review_comments,
        "diff": diff,
    }
    
    writer = MarkdownWriter()
    repo_name = config["repo"]
    header = f"# {repo_name} Pull Requests\n"
    markdown = header + writer._format_pr(complete_pr)
    
    # stdout に出力
    print(markdown)


def _run_normal(
    provider: BaseProvider,
    config: Dict[str, Any],
    pr_list: List[Dict[str, Any]],
) -> None:
    """通常モード（進捗表示付き）の実行。"""
    from pr2m_export.progress import ProgressDisplay
    
    progress = ProgressDisplay(total=len(pr_list))
    progress.start()
    
    pull_requests: List[Dict[str, Any]] = []
    for i, pr in enumerate(pr_list, start=1):
        pr_id = pr["id"]
        try:
            detail = provider.get_pull_request_detail(pr_id)
            comments = provider.get_comments(pr_id)
            review_comments = provider.get_review_comments(pr_id)
            diff = provider.get_diff(pr_id)
        except SystemExit:
            raise
        except Exception as exc:
            _error_exit(
                phenomenon=f"PR #{pr_id} の詳細情報取得に失敗しました",
                cause=str(exc),
                remediation="ネットワーク接続とAPI権限を確認してください",
            )
        
        complete_pr = { ... }  # 既存と同一
        pull_requests.append(complete_pr)
        
        progress.update(current=i, pr_id=pr_id, pr_title=detail["title"])
    
    progress.finish()
    
    # ステップ8〜10は既存のまま
    ...
```

### 3. `MarkdownWriter._format_pr()` — 変更なし

既存の `_format_pr()` メソッドをプレビューモードでも再利用する。メソッドのアクセスレベルは `_` プレフィックスのままだが、同一パッケージ内からの利用は Python の慣例として許容される。

## Data Models

### ProgressDisplay の内部状態

| 属性 | 型 | 説明 |
|------|------|------|
| `_total` | `int` | 処理対象の総PR件数 |
| `_start_time` | `float` | ループ開始時の `time.time()` 値 |
| `_stream` | `TextIO` | 出力先ストリーム（stderr） |

### CLI設定への追加

`config` 辞書に `preview: bool` を追加する。`load_config()` の変更は不要（CLI引数のマージで自動的に含まれる）。

### ETA算出ロジック

```
elapsed = time.time() - start_time
avg_per_pr = elapsed / completed_count
eta_seconds = ceil(avg_per_pr * remaining_count)
```

- `completed_count`: 処理済みPR件数（1始まり）
- `remaining_count`: `total - completed_count`
- 1件目完了時は `completed_count = 1` だが、サンプル数不足のため「残り時間計算中」を表示

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: タイトル切り詰めの正確性

*For any* Unicode文字列 `title` に対して、`truncate_title(title, 30)` の結果は以下を満たす:
- `len(title) > 30` の場合: 結果は先頭30文字 + "..." と等しい（結果の長さは33文字）
- `len(title) <= 30` の場合: 結果は `title` と等しく "..." を含まない

**Validates: Requirements 2.2, 2.3**

### Property 2: 推定残り時間のフォーマット

*For any* 正の整数 `seconds` に対して、`format_duration(seconds)` の結果は以下を満たす:
- `seconds < 60` の場合: 結果は「{seconds}秒」形式と一致する
- `seconds >= 60` の場合: 結果は「{seconds // 60}分{seconds % 60}秒」形式と一致する

**Validates: Requirements 2.4, 2.5**

### Property 3: ETA算出の正確性

*For any* 正の実数 `elapsed`、正の整数 `completed`、非負整数 `remaining` に対して、`format_eta(elapsed, completed, remaining)` が返す推定残り時間の秒数は `ceil((elapsed / completed) * remaining)` と等しい

**Validates: Requirements 6.1, 6.2**

### Property 4: 進捗行フォーマットの整合性

*For any* PR情報（id: 正の整数、title: 任意の文字列）と進捗状態（current: 1〜M、total: M）に対して、`update()` が出力する文字列は `[{current}/{total}] PR #{id} {truncated_title}` のパターンに一致する

**Validates: Requirements 1.2, 2.1**

### Property 5: 進捗出力はstderrのみ

*For any* PR一覧（1件以上）を通常モードで処理した場合、進捗関連の出力はすべて stderr に書き込まれ、stdout には一切書き込まれない

**Validates: Requirements 1.5**

### Property 6: プレビューモードは1件のみ処理

*For any* PR一覧（1件以上）に対して、プレビューモードで処理した場合、処理されるPR詳細取得は正確に1回である

**Validates: Requirements 3.2**

### Property 7: プレビューモードは通常モードと同一のMarkdownを生成

*For any* PR情報に対して、プレビューモードの stdout 出力に含まれるPR部分は `MarkdownWriter._format_pr()` に同一のPRデータを渡した結果と等しい

**Validates: Requirements 4.1**

### Property 8: プレビューモードは進捗表示を抑制

*For any* PR一覧に対して、プレビューモードで処理した場合、stderr に進捗情報（[N/M] 形式の行、「対象PR:」行、「処理完了:」行）が出力されない

**Validates: Requirements 5.1**

## Error Handling

### 進捗表示のエラー

進捗表示自体が例外を発生させた場合（stderr への書き込み失敗など）は、進捗表示をスキップしてメイン処理を継続する。進捗表示はあくまで補助的な機能であり、本体の処理を阻害してはならない。

### プレビューモードのエラー

| シナリオ | エラーメッセージ | 終了コード |
|----------|----------------|-----------|
| PR一覧が0件 | `[エラー] プレビュー対象のPRが存在しません`<br>`  現象: プレビュー対象のPRが存在しません`<br>`  原因: PR一覧の取得結果が0件です`<br>`  対処: --state や --pr-id の指定を確認してください` | 1 |
| PR詳細取得失敗 | 通常モードと同一形式 | 1 |
| API/ネットワークエラー | 通常モードと同一形式 | 1 |

すべてのエラーメッセージは既存の `_error_exit()` 関数を経由し、「現象・原因・対処」の3点セット形式を維持する。

## Testing Strategy

### テストフレームワーク

- **pytest**: ユニットテスト・統合テスト
- **hypothesis**: プロパティベーステスト（既にプロジェクトで利用中）

### プロパティベーステスト

プロパティベーステストは以下の純粋関数/ロジックに適用する:

| 対象 | テストファイル | 最小実行回数 |
|------|-------------|-------------|
| `ProgressDisplay.truncate_title()` | `tests/test_progress_properties.py` | 100 |
| `ProgressDisplay.format_duration()` | `tests/test_progress_properties.py` | 100 |
| `ProgressDisplay.format_eta()` | `tests/test_progress_properties.py` | 100 |
| 進捗行フォーマット | `tests/test_progress_properties.py` | 100 |
| プレビューモードのI/O分離 | `tests/test_cli_properties.py` | 100 |

各テストには以下のタグ形式でコメントを付与する:
```
# Feature: 0005_progress-and-preview, Property N: <property_text>
```

### ユニットテスト（example-based）

| テスト対象 | テストファイル |
|-----------|-------------|
| `--preview` 引数解析 | `tests/test_cli.py` |
| プレビューモード正常系 | `tests/test_cli.py` |
| プレビューモードPR0件 | `tests/test_cli.py` |
| プレビューモードAPI失敗 | `tests/test_cli.py` |
| 進捗表示の開始/完了メッセージ | `tests/test_progress.py` |
| 1件目の「残り時間計算中」表示 | `tests/test_progress.py` |
| ETA 0秒以下で「まもなく完了」表示 | `tests/test_progress.py` |
| `_run_preview` がファイルを書き込まない | `tests/test_cli.py` |

### テストの方針

- `ProgressDisplay` の静的メソッド（`truncate_title`, `format_eta`, `format_duration`）は純粋関数のため、プロパティテストの対象とする
- `ProgressDisplay.update()` のストリーム出力は `io.StringIO` をモックストリームとして注入しテストする
- `_run_preview` / `_run_normal` は `provider` をモックし、stdout/stderr のキャプチャでテストする
- `time.time()` は `unittest.mock.patch` で固定値を注入し、ETA計算の決定性を確保する
