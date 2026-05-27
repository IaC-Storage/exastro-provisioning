import logging

import requests

_logger = logging.getLogger(__name__)


class PlaybookLinkResource:
    """ITA の Movement-Playbook 紐付けメニューへの登録を担うリソースクラス."""

    def __init__(self, session: requests.Session, ita_base_url: str, menu: str) -> None:
        """PlaybookLinkResource の初期化.

        Args:
            session: 認証済み requests.Session.
            ita_base_url: ITA API のベース URL.
            menu: 紐付けメニュー名（オーケストレータ種別ごとに異なる）.
        """
        self._session = session
        self._url = f"{ita_base_url}/menu/{menu}/maintenance/all/"

    def link(self, movement_id: str, playbook_id: str) -> None:
        """Movement と Playbook素材を1件紐付け登録する.

        Args:
            movement_id: ITA 上の Movement ID.
            playbook_id: ITA 上の Playbook素材 ID.
        """
        payload = [
            {
                "type": "Register",
                "parameter": {
                    "movement_id": movement_id,
                    "playbook_file_id": playbook_id,
                    "discard": "0",
                },
            }
        ]
        _logger.debug("POST %s payload=%s", self._url, payload)
        resp = self._session.post(self._url, json=payload)
        _logger.debug("response body: %s", resp.json())
        resp.raise_for_status()
