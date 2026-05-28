# tests/unit/test_ita_client.py
from unittest.mock import MagicMock, patch

import pytest

from exastro_cdk.models.manifest import ConductorModel, MovementModel
from exastro_cdk.services.ita_client import ITAClient

_INIT_KWARGS = dict(
    base_url="http://localhost:30080",
    organization_id="test-org",
    workspace_id="test-ws",
    access_token="dummy-token",
)


@pytest.fixture()
def client() -> ITAClient:
    """requests.Session をモックした ITAClient インスタンス."""
    with patch("requests.Session"):
        return ITAClient(**_INIT_KWARGS)


class TestITAClientSearchPlaybooks:
    """ITAClient.search_playbooks() のテスト."""

    def test_delegates_to_playbook_files_resource(self, client: ITAClient) -> None:
        """search_playbooks() が PlaybookFilesResource.search() に委譲する."""
        client.playbook_files = MagicMock()
        client.playbook_files.search.return_value = [{"playbook_name": "hello"}]

        result = client.search_playbooks("hello")

        client.playbook_files.search.assert_called_once_with("hello")
        assert result == [{"playbook_name": "hello"}]

    def test_returns_empty_list_when_no_match(self, client: ITAClient) -> None:
        """マッチなし時に空リストを返す."""
        client.playbook_files = MagicMock()
        client.playbook_files.search.return_value = []

        result = client.search_playbooks("nonexistent")

        assert result == []


class TestITAClientLinkPlaybook:
    """ITAClient.link_playbook() のテスト."""

    @pytest.mark.parametrize(
        "orchestrator",
        ["ansible_role", "ansible_legacy", "ansible_pioneer", "terraform_cloud_ep"],
    )
    def test_delegates_to_correct_resource(
        self, client: ITAClient, orchestrator: str
    ) -> None:
        """link_playbook() が指定オーケストレータの PlaybookLinkResource.link() に委譲する."""
        mock_resource = MagicMock()
        client._playbook_links[orchestrator] = mock_resource

        client.link_playbook("mv-001", "pb-001", orchestrator)

        mock_resource.link.assert_called_once_with("mv-001", "pb-001")

    def test_unknown_orchestrator_raises_key_error(self, client: ITAClient) -> None:
        """未知の orchestrator を指定すると KeyError が発生する."""
        with pytest.raises(KeyError):
            client.link_playbook("mv-001", "pb-001", "unknown_type")


class TestITAClientExistingMethods:
    """既存 Facade メソッドへの影響がないことを確認するテスト."""

    def test_create_movement_still_works(self, client: ITAClient) -> None:
        """create_movement() が引き続き MovementResource.create() に委譲する."""
        client.movement = MagicMock()
        client.movement.create.return_value = "mv-uuid-001"
        movement = MovementModel(name="test_role", orchestrator="ansible_role")

        result = client.create_movement(movement)

        client.movement.create.assert_called_once_with(movement)
        assert result == "mv-uuid-001"

    def test_create_conductor_still_works(self, client: ITAClient) -> None:
        """create_conductor() が引き続き ConductorResource.create() に委譲する."""
        client.conductor = MagicMock()
        client.conductor.create.return_value = "cd-uuid-001"
        conductor = ConductorModel(name="Test Flow")
        movements = [MovementModel(name="role_a", orchestrator="ansible_role")]

        result = client.create_conductor(conductor, movements)

        client.conductor.create.assert_called_once_with(conductor, movements)
        assert result == "cd-uuid-001"
