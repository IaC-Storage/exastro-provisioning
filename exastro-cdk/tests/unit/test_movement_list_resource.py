# tests/unit/test_movement_list_resource.py
import logging
from unittest.mock import MagicMock

import pytest
import requests

from exastro_cdk.services.resources.movement_list import MovementListResource

_BASE_URL = "http://localhost:30080/api/test-org/workspaces/test-ws/ita"


def _make_mock_session(data: list | None = None) -> MagicMock:
    session = MagicMock(spec=requests.Session)
    session.post.return_value.raise_for_status = MagicMock()
    session.post.return_value.json.return_value = {
        "result": "000-00000",
        "data": data
        if data is not None
        else [
            {
                "parameter": {
                    "movement_name": "ansible_role_OS-RH_setup_nginx",
                    "remarks": "Nginx のインストール・設定",
                    "discard": "0",
                }
            },
        ],
    }
    return session


def _make_resource(
    mock_session: MagicMock, orchestrator: str = "ansible_role"
) -> MovementListResource:
    return MovementListResource(
        session=mock_session, ita_base_url=_BASE_URL, orchestrator=orchestrator
    )


class TestMovementListResourceSearch:
    """MovementListResource.search() の単体テスト."""

    def test_posts_to_correct_url_ansible_role(self) -> None:
        """ansible_role オーケストレータで正しいメニュー URL に POST する."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session, "ansible_role")

        resource.search("nginx")

        url = mock_session.post.call_args.args[0]
        assert "movement_list_ansible_role/filter/" in url

    @pytest.mark.parametrize(
        "orchestrator, expected_menu",
        [
            ("ansible_legacy", "movement_list_ansible_legacy"),
            ("ansible_pioneer", "movement_list_ansible_pioneer"),
            ("terraform_cloud_ep", "movement_list_terraform_cloud_ep"),
        ],
    )
    def test_posts_to_correct_menu_per_orchestrator(
        self, orchestrator: str, expected_menu: str
    ) -> None:
        """オーケストレータごとに正しいメニュー URL に POST する."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session, orchestrator)

        resource.search("keyword")

        url = mock_session.post.call_args.args[0]
        assert expected_menu in url

    def test_returns_parameter_list(self) -> None:
        """レスポンスの data[*].parameter を抽出して返す."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)

        result = resource.search("nginx")

        assert result == [
            {
                "movement_name": "ansible_role_OS-RH_setup_nginx",
                "remarks": "Nginx のインストール・設定",
                "discard": "0",
            }
        ]

    def test_excludes_discarded_records(self) -> None:
        """discard=1 のレコードは結果に含まれない."""
        data = [
            {"parameter": {"movement_name": "active_movement", "discard": "0"}},
            {"parameter": {"movement_name": "discarded_movement", "discard": "1"}},
        ]
        mock_session = _make_mock_session(data=data)
        resource = _make_resource(mock_session)

        result = resource.search("")

        names = [r["movement_name"] for r in result]
        assert "active_movement" in names
        assert "discarded_movement" not in names

    def test_includes_records_without_discard_field(self) -> None:
        """Discard フィールドが存在しないレコードは除外しない."""
        data = [
            {"parameter": {"movement_name": "no_discard_field"}},
        ]
        mock_session = _make_mock_session(data=data)
        resource = _make_resource(mock_session)

        result = resource.search("")

        assert len(result) == 1
        assert result[0]["movement_name"] == "no_discard_field"

    def test_keyword_is_sent_as_partial_match(self) -> None:
        """キーワードが ~keyword の部分一致形式で POST される."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)

        resource.search("nginx")

        body = mock_session.post.call_args.kwargs.get(
            "json"
        ) or mock_session.post.call_args[1].get("json")
        assert body == {"movement_name": {"NORMAL": "nginx"}}

    def test_empty_keyword_sends_empty_body(self) -> None:
        """空キーワードのとき body なしで POST される（全件取得）."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)

        resource.search("")

        body = mock_session.post.call_args.kwargs.get(
            "json"
        ) or mock_session.post.call_args[1].get("json")
        assert body == {}

    def test_returns_empty_list_when_data_is_null(self) -> None:
        """Data が null のとき空リストを返す."""
        mock_session = _make_mock_session(data=None)
        mock_session.post.return_value.json.return_value = {
            "result": "000-00000",
            "data": None,
        }
        resource = _make_resource(mock_session)

        result = resource.search("nonexistent")

        assert result == []

    def test_returns_empty_list_when_data_is_empty(self) -> None:
        """Data が空配列のとき空リストを返す."""
        mock_session = _make_mock_session(data=[])
        resource = _make_resource(mock_session)

        result = resource.search("nonexistent")

        assert result == []

    def test_http_error_propagates(self) -> None:
        """ITA API がエラーを返した場合、HTTPError がそのまま伝播する."""
        mock_session = _make_mock_session()
        mock_session.post.return_value.raise_for_status.side_effect = (
            requests.HTTPError("500 Internal Server Error")
        )
        resource = _make_resource(mock_session)

        with pytest.raises(requests.HTTPError):
            resource.search("nginx")

    def test_raise_for_status_is_called(self) -> None:
        """POST 後に raise_for_status() が呼ばれる."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)

        resource.search("nginx")

        mock_session.post.return_value.raise_for_status.assert_called_once()


class TestMovementListResourceLogging:
    """MovementListResource.search() のログ出力テスト."""

    def test_search_logs_post_url(self, caplog: pytest.LogCaptureFixture) -> None:
        """search() が POST 先 URL を DEBUG ログに出力する."""
        with caplog.at_level(
            logging.DEBUG,
            logger="exastro_cdk.services.resources.movement_list",
        ):
            _make_resource(_make_mock_session()).search("nginx")

        assert any(
            "movement_list_ansible_role/filter/" in r.message for r in caplog.records
        )
