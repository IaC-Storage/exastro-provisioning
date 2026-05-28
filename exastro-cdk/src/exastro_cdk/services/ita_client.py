# exastro-cdk/src/exastro_cdk/services/ita_client.py
# ITA APIとの通信を担当するFacade
# 各リソースの実装は services/resources/ 配下に分離されている

import requests

from exastro_cdk.models.manifest import ConductorModel, MovementModel
from exastro_cdk.services.resources import (
    ConductorResource,
    MovementListResource,
    MovementResource,
    PlaybookFilesResource,
    PlaybookLinkResource,
)

# Movement-Playbook 紐付けメニュー名（オーケストレータ種別ごとに異なる）
_PLAYBOOK_LINK_MENUS = {
    "ansible_legacy": "movement_list_ansible_legacy_playbook_link",
    "ansible_pioneer": "movement_list_ansible_pioneer_playbook_link",
    "ansible_role": "movement_list_ansible_role_playbook_link",
    "terraform_cloud_ep": "movement_list_terraform_cloud_ep_playbook_link",
}


class ITAClient:
    """ITA (IT Automation) APIクライアントのFacade.

    各リソース操作はリソース別クラス (MovementResource, ConductorResource) に委譲する。
    呼び出し側は本クラスのメソッドのみを使用し、内部実装の詳細を意識しない。
    """

    def __init__(
        self,
        base_url: str,
        organization_id: str,
        workspace_id: str,
        access_token: str,
    ) -> None:
        """ITAClient の初期化.

        Args:
            base_url: Exastro のベース URL (例: https://exastro.example.com)
            organization_id: オーガナイゼーション ID
            workspace_id: ワークスペース ID
            access_token: Bearer アクセストークン
        """
        session = requests.Session()
        session.headers.update(
            {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {access_token}",
            }
        )
        ita_base_url = f"{base_url}/api/{organization_id}/workspaces/{workspace_id}/ita"

        self.movement = MovementResource(session, ita_base_url)
        self.conductor = ConductorResource(session, ita_base_url)
        self.playbook_files = PlaybookFilesResource(session, ita_base_url)
        self._playbook_links = {
            orchestrator: PlaybookLinkResource(session, ita_base_url, menu)
            for orchestrator, menu in _PLAYBOOK_LINK_MENUS.items()
        }
        self._movement_lists = {
            orchestrator: MovementListResource(session, ita_base_url, orchestrator)
            for orchestrator in [
                "ansible_role",
                "ansible_legacy",
                "ansible_pioneer",
                "terraform_cloud_ep",
            ]
        }

    def create_movement(self, movement: MovementModel) -> str:
        """MovementをITAに登録し、払い出された movement_id を返す."""
        return self.movement.create(movement)

    def create_conductor(
        self, conductor: ConductorModel, movements: list[MovementModel]
    ) -> str:
        """ConductorをITAに登録し、払い出された conductor_class_id を返す."""
        return self.conductor.create(conductor, movements)

    def search_playbooks(self, keyword: str) -> list[dict]:
        """Playbook素材集をキーワードで部分一致検索する."""
        return self.playbook_files.search(keyword)

    def search_movements(
        self, keyword: str, orchestrator: str, limit: int = 20
    ) -> list[dict]:
        """Movement 一覧をキーワードで検索して返す（指定オーケストレータのメニューを対象）.

        Args:
            keyword: 検索キーワード（movement_name に部分一致）。空文字の場合は全件取得。
            orchestrator: 検索対象のオーケストレータ種別。
            limit: 返却件数の上限。

        Returns:
            マッチした Movement の parameter 辞書リスト（最大 limit 件）.

        Raises:
            KeyError: 未知の orchestrator が指定された場合.
        """
        resource = self._movement_lists[orchestrator]
        return resource.search(keyword)[:limit]

    def link_playbook(
        self, movement_id: str, playbook_id: str, orchestrator: str
    ) -> None:
        """Movement と Playbook素材を紐付け登録する.

        Args:
            movement_id: ITA 上の Movement ID.
            playbook_id: ITA 上の Playbook素材 ID.
            orchestrator: オーケストレータ種別
                          (ansible_role / ansible_legacy / ansible_pioneer / terraform_cloud_ep)

        Raises:
            KeyError: 未知の orchestrator が指定された場合.
        """
        self._playbook_links[orchestrator].link(movement_id, playbook_id)
