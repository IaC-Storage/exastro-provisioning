import logging

import requests

_logger = logging.getLogger(__name__)

_ORCHESTRATOR_MENUS: dict[str, str] = {
    "ansible_role": "movement_list_ansible_role",
    "ansible_legacy": "movement_list_ansible_legacy",
    "ansible_pioneer": "movement_list_ansible_pioneer",
    "terraform_cloud_ep": "movement_list_terraform_cloud_ep",
}


class MovementListResource:
    """ITA の Movement 一覧メニューを操作するリソースクラス."""

    def __init__(
        self,
        session: requests.Session,
        ita_base_url: str,
        orchestrator: str = "ansible_role",
    ) -> None:
        """MovementListResource の初期化.

        Args:
            session: 認証済み requests.Session.
            ita_base_url: ITA API のベース URL.
            orchestrator: オーケストレータ種別（メニュー名の選択に使用）.
        """
        self._session = session
        self._ita_base_url = ita_base_url
        self._menu = _ORCHESTRATOR_MENUS[orchestrator]

    def search(self, keyword: str) -> list[dict]:
        """Movement 名で部分一致検索し parameter 一覧を返す.

        Args:
            keyword: 検索キーワード（movement_name に部分一致）。空文字の場合は全件取得。

        Returns:
            マッチしたレコードの parameter 辞書リスト。0件なら空リスト.
        """
        url = f"{self._ita_base_url}/menu/{self._menu}/filter/"
        body: dict = {}
        if keyword:
            body = {"movement_name": {"NORMAL": f"{keyword}"}}
        _logger.debug("POST %s body=%s", url, body)
        resp = self._session.post(url, json=body)
        _logger.debug("response body: %s", resp.json())
        resp.raise_for_status()
        data = resp.json().get("data") or []
        return [
            item["parameter"]
            for item in data
            if item["parameter"].get("discard") != "1"
        ]
