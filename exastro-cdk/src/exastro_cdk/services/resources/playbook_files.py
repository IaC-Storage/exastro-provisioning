import logging

import requests

_logger = logging.getLogger(__name__)


class PlaybookFilesResource:
    """ITA の Playbook素材集（playbook_files メニュー）を操作するリソースクラス."""

    MENU = "playbook_files"

    def __init__(self, session: requests.Session, ita_base_url: str) -> None:
        """PlaybookFilesResource の初期化.

        Args:
            session: 認証済み requests.Session.
            ita_base_url: ITA API のベース URL.
        """
        self._session = session
        self._ita_base_url = ita_base_url

    def search(self, keyword: str) -> list[dict]:
        """playbook_name で部分一致検索し parameter 一覧を返す.

        Args:
            keyword: 検索キーワード（playbook_name に部分一致）.

        Returns:
            マッチしたレコードの parameter 辞書リスト。0件なら空リスト.
        """
        url = f"{self._ita_base_url}/menu/{self.MENU}/filter/"
        body = {"playbook_name": {"NORMAL": f"{keyword}"}}
        _logger.debug("POST %s body=%s", url, body)
        resp = self._session.post(url + "?file=no", json=body)
        _logger.debug("response body: %s", resp.json())
        resp.raise_for_status()
        data = resp.json().get("data") or []
        return [
            item["parameter"]
            for item in data
            if item["parameter"].get("discard") != "1"
        ]
