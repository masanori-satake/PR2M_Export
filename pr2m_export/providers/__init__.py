"""プロバイダパッケージ。Gitサービスごとのプロバイダ実装を格納する。"""

from pr2m_export.providers.github import GitHubProvider

__all__ = ["GitHubProvider"]
