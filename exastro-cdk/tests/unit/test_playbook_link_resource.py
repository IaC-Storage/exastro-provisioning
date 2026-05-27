# tests/unit/test_playbook_link_resource.py
import logging
from unittest.mock import MagicMock

import pytest
import requests

from exastro_cdk.services.resources.playbook_link import PlaybookLinkResource

_BASE_URL = "http://localhost:30080/api/test-org/workspaces/test-ws/ita"
_MENU = "movement_list_ansible_role_playbook_link"


def _make_mock_session() -> MagicMock:
    session = MagicMock(spec=requests.Session)
    session.post.return_value.raise_for_status = MagicMock()
    session.post.return_value.json.return_value = {
        "result": "000-00000",
        "data": {"Register": 1},
    }
    return session


def _make_resource(mock_session: MagicMock) -> PlaybookLinkResource:
    return PlaybookLinkResource(
        session=mock_session, ita_base_url=_BASE_URL, menu=_MENU
    )


class TestPlaybookLinkResourceLink:
    """PlaybookLinkResource.link() の単体テスト."""

    def test_posts_to_correct_url(self) -> None:
        """正しいメニュー URL（{menu}/maintenance/all/）に POST する."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)

        resource.link("mv-uuid-001", "pb-uuid-001")

        url = mock_session.post.call_args.args[0]
        assert url.startswith(_BASE_URL)
        assert url.endswith(f"{_MENU}/maintenance/all/")

    def test_payload_structure(self) -> None:
        """Payload が type='Register' と parameter キーを持つこと."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)

        resource.link("mv-uuid-001", "pb-uuid-001")

        payload = mock_session.post.call_args.kwargs["json"]
        assert isinstance(payload, list)
        assert len(payload) == 1
        item = payload[0]
        assert item["type"] == "Register"
        assert "parameter" in item

    def test_payload_values(self) -> None:
        """渡した movement_id / playbook_id が parameter に反映される."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)

        resource.link("mv-uuid-001", "pb-uuid-002")

        param = mock_session.post.call_args.kwargs["json"][0]["parameter"]
        assert param["movement_id"] == "mv-uuid-001"
        assert param["playbook_file_id"] == "pb-uuid-002"
        assert param["discard"] == "0"

    def test_http_error_propagates(self) -> None:
        """ITA API がエラーを返した場合、HTTPError がそのまま伝播する."""
        mock_session = _make_mock_session()
        mock_session.post.return_value.raise_for_status.side_effect = (
            requests.HTTPError("500 Internal Server Error")
        )
        resource = _make_resource(mock_session)

        with pytest.raises(requests.HTTPError):
            resource.link("mv-uuid-001", "pb-uuid-001")

    def test_raise_for_status_is_called(self) -> None:
        """POST 成功後に raise_for_status() が呼ばれる."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)

        resource.link("mv-uuid-001", "pb-uuid-001")

        mock_session.post.return_value.raise_for_status.assert_called_once()


class TestPlaybookLinkResourceLogging:
    """PlaybookLinkResource.link() のログ出力テスト."""

    def test_link_logs_post_url(self, caplog: pytest.LogCaptureFixture) -> None:
        """link() が POST 先 URL を DEBUG ログに出力する."""
        with caplog.at_level(
            logging.DEBUG,
            logger="exastro_cdk.services.resources.playbook_link",
        ):
            _make_resource(_make_mock_session()).link("mv-uuid-001", "pb-uuid-001")

        assert any(_MENU in r.message for r in caplog.records)

    def test_link_logs_response_body_before_raise(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        """HTTPError 時でも raise_for_status() 前に response body がログに残る."""
        mock_session = _make_mock_session()
        mock_session.post.return_value.json.return_value = {
            "message": "ITA error detail"
        }
        mock_session.post.return_value.raise_for_status.side_effect = (
            requests.HTTPError("499")
        )

        with caplog.at_level(
            logging.DEBUG,
            logger="exastro_cdk.services.resources.playbook_link",
        ):
            with pytest.raises(requests.HTTPError):
                _make_resource(mock_session).link("mv-uuid-001", "pb-uuid-001")

        assert any("ITA error detail" in r.message for r in caplog.records)
