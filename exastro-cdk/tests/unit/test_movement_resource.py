# tests/unit/test_movement_resource.py
import logging
from unittest.mock import MagicMock

import pytest
import requests

from exastro_cdk.models.manifest import MovementModel
from exastro_cdk.services.resources.movement import MovementResource

_BASE_URL = "http://localhost:30080/api/test-org/workspaces/test-ws/ita"


def _make_resource(mock_session: MagicMock) -> MovementResource:
    return MovementResource(session=mock_session, ita_base_url=_BASE_URL)


def _make_mock_session() -> MagicMock:
    session = MagicMock(spec=requests.Session)
    session.post.return_value.raise_for_status = MagicMock()
    session.post.return_value.json.return_value = {
        "result": "000-00000",
        "message": "SUCCESS",
        "data": {
            "IdList": ["test-uuid-1234"],
            "Register": 1,
            "Update": 0,
            "Delete": 0,
            "Restore": 0,
            "Discard": 0,
        },
    }
    return session


class TestMovementResourceCreate:
    """MovementResource.create() の単体テスト."""

    @pytest.mark.parametrize(
        ("orchestrator", "expected_menu"),
        [
            ("ansible_role", "movement_list_ansible_role"),
            ("ansible_legacy", "movement_list_ansible_legacy"),
            ("ansible_pioneer", "movement_list_ansible_pioneer"),
            ("terraform_cloud_ep", "movement_list_terraform_cloud_ep"),
        ],
    )
    def test_posts_to_correct_menu_url(
        self, orchestrator: str, expected_menu: str
    ) -> None:
        """各 orchestrator 種別に対して正しいメニュー URL に POST する."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)
        movement = MovementModel(name="my_role", orchestrator=orchestrator)

        resource.create(movement)

        url = mock_session.post.call_args.args[0]
        assert expected_menu in url
        assert url.startswith(_BASE_URL)
        assert url.endswith("/maintenance/all/")

    def test_posts_rendered_json_body(self) -> None:
        """JSON ボディに movement_name・discard・host_specific_format が含まれる."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)
        movement = MovementModel(
            name="os_setup",
            description="OS基本設定",
            orchestrator="ansible_role",
            host_specific_format="IP",
        )

        resource.create(movement)

        body = mock_session.post.call_args.kwargs["json"]
        assert isinstance(body, list)
        assert len(body) == 1
        param = body[0]["parameter"]
        assert param["movement_name"] == "os_setup"
        assert param["discard"] == "0"
        assert param["host_specific_format"] == "IP"

    def test_http_error_propagates(self) -> None:
        """ITA API がエラーを返した場合、HTTPError がそのまま伝播する."""
        mock_session = _make_mock_session()
        mock_session.post.return_value.raise_for_status.side_effect = (
            requests.HTTPError("500 Internal Server Error")
        )
        resource = _make_resource(mock_session)
        movement = MovementModel(name="role_a", orchestrator="ansible_role")

        with pytest.raises(requests.HTTPError):
            resource.create(movement)

    def test_unknown_orchestrator_raises_key_error(self) -> None:
        """未知の orchestrator 名を指定すると KeyError が発生する."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)
        movement = MovementModel(name="role_a", orchestrator="unknown_type")

        with pytest.raises(KeyError):
            resource.create(movement)

    def test_raise_for_status_is_called(self) -> None:
        """POST 成功後に raise_for_status() が呼ばれる."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)
        movement = MovementModel(name="role_b", orchestrator="ansible_role")

        resource.create(movement)

        mock_session.post.return_value.raise_for_status.assert_called_once()

    def test_description_is_passed_as_remarks(self) -> None:
        """movement.description が remarks として JSON ボディに渡される."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)
        movement = MovementModel(
            name="role_c", orchestrator="ansible_role", description="テスト説明"
        )

        resource.create(movement)

        body = mock_session.post.call_args.kwargs["json"]
        param = body[0]["parameter"]
        assert param["remarks"] == "テスト説明"

    def test_returns_movement_id_from_response(self) -> None:
        """POST レスポンスから movement_id を抽出して返却する."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)
        movement = MovementModel(name="os_setup", orchestrator="ansible_role")

        result = resource.create(movement)

        assert result == "test-uuid-1234"


class TestMovementResourceLogging:
    """MovementResource.create() のログ出力テスト."""

    def test_create_logs_post_url(self, caplog: pytest.LogCaptureFixture) -> None:
        """create() が POST 先 URL を DEBUG ログに出力する."""
        with caplog.at_level(
            logging.DEBUG, logger="exastro_cdk.services.resources.movement"
        ):
            _make_resource(_make_mock_session()).create(
                MovementModel(name="os_setup", orchestrator="ansible_role")
            )

        assert any("movement_list_ansible_role" in r.message for r in caplog.records)

    def test_create_logs_response_body_before_raise(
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
            logging.DEBUG, logger="exastro_cdk.services.resources.movement"
        ):
            with pytest.raises(requests.HTTPError):
                _make_resource(mock_session).create(
                    MovementModel(name="role_a", orchestrator="ansible_role")
                )

        assert any("ITA error detail" in r.message for r in caplog.records)
