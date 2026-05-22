# tests/unit/test_conductor_resource.py
import logging
from unittest.mock import MagicMock

import pytest
import requests

from exastro_cdk.models.manifest import ConductorModel, MovementModel
from exastro_cdk.services.resources.conductor import ConductorResource

_BASE_URL = "http://localhost:30080/api/test-org/workspaces/test-ws/ita"
_CONDUCTOR_CLASS_ID = "test-conductor-uuid-5678"


def _make_resource(mock_session: MagicMock) -> ConductorResource:
    return ConductorResource(session=mock_session, ita_base_url=_BASE_URL)


def _make_mock_session() -> MagicMock:
    session = MagicMock(spec=requests.Session)
    session.post.return_value.raise_for_status = MagicMock()
    session.post.return_value.json.return_value = {
        "result": "000-00000",
        "data": {"conductor_class_id": _CONDUCTOR_CLASS_ID},
    }
    return session


def _make_movements(n: int = 1) -> list[MovementModel]:
    return [
        MovementModel(
            name=f"movement_{i}",
            orchestrator="ansible_role",
            movement_id=f"mv-uuid-{i}",
        )
        for i in range(n)
    ]


class TestConductorResourceCreate:
    """ConductorResource.create() の単体テスト."""

    def test_posts_to_correct_url(self) -> None:
        """正しいエンドポイント URL に POST する."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)
        conductor = ConductorModel(name="test-conductor")

        resource.create(conductor, _make_movements())

        url = mock_session.post.call_args.args[0]
        assert url.startswith(_BASE_URL)
        assert "conductor_class_edit" in url
        assert "conductor/class/maintenance" in url

    def test_config_counts_for_single_movement(self) -> None:
        """Movement 1 件の config カウントが正しい (nodeNumber=3, terminalNumber=4, edgeNumber=2)."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)
        conductor = ConductorModel(name="test-conductor")

        resource.create(conductor, _make_movements(1))

        body = mock_session.post.call_args.kwargs["json"]
        config = body["config"]
        assert config["nodeNumber"] == 3
        assert config["terminalNumber"] == 4
        assert config["edgeNumber"] == 2

    def test_config_counts_for_two_movements(self) -> None:
        """Movement 2 件の config カウントが正しい (nodeNumber=4, terminalNumber=6, edgeNumber=3)."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)
        conductor = ConductorModel(name="test-conductor")

        resource.create(conductor, _make_movements(2))

        body = mock_session.post.call_args.kwargs["json"]
        config = body["config"]
        assert config["nodeNumber"] == 4
        assert config["terminalNumber"] == 6
        assert config["edgeNumber"] == 3

    def test_conductor_name_in_payload(self) -> None:
        """ペイロードの conductor.conductor_name に ConductorModel.name が入る."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)
        conductor = ConductorModel(name="my-conductor", description="テスト説明")

        resource.create(conductor, _make_movements())

        body = mock_session.post.call_args.kwargs["json"]
        assert body["conductor"]["conductor_name"] == "my-conductor"
        assert body["conductor"]["note"] == "テスト説明"

    def test_movement_id_and_orchestra_id_in_node(self) -> None:
        """Movement ノードに movement_id と orchestra_id が正しく設定される."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)
        conductor = ConductorModel(name="c")
        movements = [
            MovementModel(name="m", orchestrator="ansible_role", movement_id="mv-123")
        ]

        resource.create(conductor, movements)

        body = mock_session.post.call_args.kwargs["json"]
        node = body["node-3"]
        assert node["type"] == "movement"
        assert node["movement_id"] == "mv-123"
        assert node["orchestra_id"] == "3"

    def test_start_and_end_nodes_present(self) -> None:
        """node-1 (start) と node-2 (end) が必ず含まれる."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)

        resource.create(ConductorModel(name="c"), _make_movements())

        body = mock_session.post.call_args.kwargs["json"]
        assert body["node-1"]["type"] == "start"
        assert body["node-2"]["type"] == "end"

    def test_returns_conductor_class_id(self) -> None:
        """レスポンスから conductor_class_id を抽出して返す."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)

        result = resource.create(ConductorModel(name="c"), _make_movements())

        assert result == _CONDUCTOR_CLASS_ID

    def test_http_error_propagates(self) -> None:
        """ITA API がエラーを返した場合、HTTPError がそのまま伝播する."""
        mock_session = _make_mock_session()
        mock_session.post.return_value.raise_for_status.side_effect = (
            requests.HTTPError("500 Internal Server Error")
        )
        resource = _make_resource(mock_session)

        with pytest.raises(requests.HTTPError):
            resource.create(ConductorModel(name="c"), _make_movements())

    def test_unknown_orchestrator_raises_key_error(self) -> None:
        """未知の orchestrator を持つ Movement を指定すると KeyError が発生する."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)
        movements = [
            MovementModel(name="m", orchestrator="unknown_type", movement_id="mv-1")
        ]

        with pytest.raises(KeyError):
            resource.create(ConductorModel(name="c"), movements)

    def test_raise_for_status_is_called(self) -> None:
        """POST 成功後に raise_for_status() が呼ばれる."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)

        resource.create(ConductorModel(name="c"), _make_movements())

        mock_session.post.return_value.raise_for_status.assert_called_once()

    def test_multi_movement_node_numbering(self) -> None:
        """N=3 の場合、node-3, node-4, node-5 が生成され line-4 が最終エッジになる."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)

        resource.create(ConductorModel(name="c"), _make_movements(3))

        body = mock_session.post.call_args.kwargs["json"]
        assert "node-3" in body
        assert "node-4" in body
        assert "node-5" in body
        assert "line-4" in body
        assert body["line-4"]["inNode"] == "node-2"


class TestConductorResourceLogging:
    """ConductorResource.create() のログ出力テスト."""

    def test_create_logs_post_url(self, caplog: pytest.LogCaptureFixture) -> None:
        """create() が POST 先 URL を DEBUG ログに出力する."""
        with caplog.at_level(
            logging.DEBUG, logger="exastro_cdk.services.resources.conductor"
        ):
            _make_resource(_make_mock_session()).create(
                ConductorModel(name="c"), _make_movements()
            )

        assert any("conductor_class_edit" in r.message for r in caplog.records)

    def test_create_logs_response_body_before_raise(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        """HTTPError 時でも raise_for_status() 前に response body がログに残る."""
        mock_session = _make_mock_session()
        mock_session.post.return_value.json.return_value = {
            "message": "conductor error detail"
        }
        mock_session.post.return_value.raise_for_status.side_effect = (
            requests.HTTPError("499")
        )

        with caplog.at_level(
            logging.DEBUG, logger="exastro_cdk.services.resources.conductor"
        ):
            with pytest.raises(requests.HTTPError):
                _make_resource(mock_session).create(
                    ConductorModel(name="c"), _make_movements()
                )

        assert any("conductor error detail" in r.message for r in caplog.records)
