"""プロバイダ基底クラス。全Gitサービスプロバイダ共通のインターフェースを定義する。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class BaseProvider(ABC):
    """Gitサービスプロバイダの抽象基底クラス。"""

    @abstractmethod
    def list_pull_requests(self) -> list[dict[str, Any]]:
        """PR一覧を取得する。

        Returns:
            PR情報の辞書リスト
        """
        ...

    @abstractmethod
    def get_pull_request_detail(self, pr_id: int) -> dict[str, Any]:
        """特定PRの詳細情報を取得する。

        Args:
            pr_id: PR番号

        Returns:
            タイトル、説明、ステータス、作成者を含む辞書
        """
        ...

    @abstractmethod
    def get_comments(self, pr_id: int) -> list[dict[str, Any]]:
        """特定PRのコメント一覧を取得する。

        Args:
            pr_id: PR番号

        Returns:
            コメント情報の辞書リスト
        """
        ...

    @abstractmethod
    def get_review_comments(self, pr_id: int) -> list[dict[str, Any]]:
        """特定PRのレビューコメント一覧を取得する。

        Args:
            pr_id: PR番号

        Returns:
            レビューコメント情報の辞書リスト
        """
        ...

    @abstractmethod
    def get_diff(self, pr_id: int) -> str:
        """特定PRの差分情報を取得する。

        Args:
            pr_id: PR番号

        Returns:
            差分情報の文字列
        """
        ...
