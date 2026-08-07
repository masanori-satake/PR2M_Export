"""providers/base.py モジュールのスモークテスト。抽象基底クラスの動作を検証する。"""

import pytest

from pr2m_export.providers.base import BaseProvider


class TestBaseProviderImport:
    """BaseProvider モジュールのインポート検証。"""

    def test_import_module(self):
        """モジュールが正常にインポートできることを検証する。"""
        from pr2m_export.providers import base

        assert hasattr(base, "BaseProvider")

    def test_base_provider_is_abstract(self):
        """BaseProvider を直接インスタンス化できないことを検証する。"""
        with pytest.raises(TypeError):
            BaseProvider()


class TestBaseProviderSubclass:
    """BaseProvider サブクラスの動作検証。"""

    def test_incomplete_subclass_raises_type_error(self):
        """一部メソッド未実装のサブクラスがインスタンス化時に TypeError を送出することを検証する。"""

        class IncompleteProvider(BaseProvider):
            def list_pull_requests(self):
                return []

        with pytest.raises(TypeError):
            IncompleteProvider()

    def test_complete_subclass_instantiates(self):
        """全メソッド実装済みサブクラスが正常にインスタンス化できることを検証する。"""

        class CompleteProvider(BaseProvider):
            def list_pull_requests(self):
                return []

            def get_pull_request_detail(self, pr_id):
                return {}

            def get_comments(self, pr_id):
                return []

            def get_review_comments(self, pr_id):
                return []

            def get_diff(self, pr_id):
                return ""

        provider = CompleteProvider()
        assert provider is not None

    def test_complete_subclass_methods_callable(self):
        """全メソッドが呼び出し可能であることを検証する。"""

        class CompleteProvider(BaseProvider):
            def list_pull_requests(self):
                return [{"id": 1}]

            def get_pull_request_detail(self, pr_id):
                return {"id": pr_id}

            def get_comments(self, pr_id):
                return [{"text": "comment"}]

            def get_review_comments(self, pr_id):
                return [{"text": "review"}]

            def get_diff(self, pr_id):
                return "diff content"

        provider = CompleteProvider()
        assert provider.list_pull_requests() == [{"id": 1}]
        assert provider.get_pull_request_detail(1) == {"id": 1}
        assert provider.get_comments(1) == [{"text": "comment"}]
        assert provider.get_review_comments(1) == [{"text": "review"}]
        assert provider.get_diff(1) == "diff content"
