from pathlib import Path
from unittest.mock import MagicMock, call, patch

import pytest
import requests

from exastro_cdk.core.config import ConfigurationError, ExastroConfig, load_config
from exastro_cdk.core.engine import CDKEngine
from exastro_cdk.models.manifest import (
    ConductorModel,
    ManifestModel,
    MovementModel,
    PlaybookBindingModel,
)

_DUMMY_CONFIG = ExastroConfig(
    base_url="http://localhost:30080",
    organization="test-org",
    workspace="test-ws",
    refresh_token="dummy-refresh",
)


@pytest.fixture()
def temp_project_dir(tmp_path: Path) -> Path:
    """一時的なプロジェクトディレクトリ."""
    d = tmp_path / "my-test-project"
    d.mkdir()
    return d


@pytest.fixture()
def mock_manifest() -> ManifestModel:
    """テスト用 ManifestModel."""
    return ManifestModel(
        workspace_id="test-workspace",
        conductor=ConductorModel(name="Test Flow", description="Desc"),
        movements=[
            MovementModel(
                name="test_role_1", orchestrator="ansible_role", description="desc 1"
            ),
            MovementModel(
                name="test_role_2", orchestrator="ansible_role", description="desc 2"
            ),
        ],
    )


class TestScaffoldLocalFiles:
    """_scaffold_local_files のテスト."""

    def test_creates_role_directories(
        self, temp_project_dir: Path, mock_manifest: ManifestModel
    ) -> None:
        """ManifestのMovement分だけAnsible Roleディレクトリが生成される."""
        engine = CDKEngine(temp_project_dir)
        engine._scaffold_local_files(mock_manifest)

        for movement in mock_manifest.movements:
            role_path = temp_project_dir / "ansible" / "roles" / movement.name
            assert (role_path / "tasks" / "main.yml").exists()
            assert (role_path / "defaults" / "main.yml").exists()

    def test_idempotent(
        self, temp_project_dir: Path, mock_manifest: ManifestModel
    ) -> None:
        """2回実行してもエラーにならない (exist_ok=True)."""
        engine = CDKEngine(temp_project_dir)
        engine._scaffold_local_files(mock_manifest)
        engine._scaffold_local_files(mock_manifest)  # 2回目もエラーなし


class TestCreateManifestFromTemplate:
    """_create_manifest / Stage1 のテスト."""

    def test_generates_manifest_yaml(self, temp_project_dir: Path) -> None:
        """初回 run_init_process で manifest.yaml が生成される."""
        engine = CDKEngine(temp_project_dir)
        engine.run_init_process()

        manifest_path = temp_project_dir / "manifest.yaml"
        assert manifest_path.exists()
        content = manifest_path.read_text(encoding="utf-8")
        assert "workspace_id" in content

    def test_stage1_does_not_call_ita(self, temp_project_dir: Path) -> None:
        """Stage1 (manifest.yaml なし) ではITA登録は行われない."""
        engine = CDKEngine(temp_project_dir)
        with patch("exastro_cdk.core.engine.load_config") as mock_load_config:
            engine.run_init_process()
            mock_load_config.assert_not_called()


class TestSyncInitialItaStructure:
    """_sync_initial_ita_structure のテスト."""

    def test_calls_create_movement_for_each_movement(
        self, temp_project_dir: Path, mock_manifest: ManifestModel
    ) -> None:
        """各MovementにつきITAClientのcreate_movementが1回ずつ呼ばれる."""
        engine = CDKEngine(temp_project_dir)
        mock_client = MagicMock()
        mock_client.create_movement.return_value = "mock-movement-id"
        mock_client.create_conductor.return_value = "mock-conductor-id"

        with (
            patch(
                "exastro_cdk.core.engine.fetch_access_token", return_value="dummy-token"
            ),
            patch("exastro_cdk.core.engine.ITAClient", return_value=mock_client),
        ):
            engine._sync_initial_ita_structure(mock_manifest, _DUMMY_CONFIG)

        assert mock_client.create_movement.call_count == 2
        calls = mock_client.create_movement.call_args_list
        assert calls[0] == call(mock_manifest.movements[0])
        assert calls[1] == call(mock_manifest.movements[1])

    def test_uses_manifest_workspace_id_for_ita_client(
        self, temp_project_dir: Path, mock_manifest: ManifestModel
    ) -> None:
        """manifest.workspace_id が config.workspace より優先してITAClientに渡される."""
        engine = CDKEngine(temp_project_dir)
        mock_client = MagicMock()
        mock_client.create_movement.return_value = "mock-movement-id"
        mock_client.create_conductor.return_value = "mock-conductor-id"

        with (
            patch("exastro_cdk.core.engine.fetch_access_token", return_value="tok"),
            patch(
                "exastro_cdk.core.engine.ITAClient", return_value=mock_client
            ) as patched_client,
        ):
            engine._sync_initial_ita_structure(mock_manifest, _DUMMY_CONFIG)

        _, kwargs = patched_client.call_args
        assert kwargs["workspace_id"] == "test-workspace"  # manifest の値

    def test_falls_back_to_config_workspace_when_manifest_workspace_is_none(
        self, temp_project_dir: Path
    ) -> None:
        """manifest.workspace_id が None の場合、config.workspace にフォールバックする."""
        manifest_no_ws = ManifestModel(
            workspace_id=None,  # type: ignore[arg-type]
            movements=[MovementModel(name="role_a", orchestrator="ansible_role")],
        )
        engine = CDKEngine(temp_project_dir)
        mock_client = MagicMock()
        mock_client.create_movement.return_value = "mock-movement-id"
        mock_client.create_conductor.return_value = "mock-conductor-id"

        with (
            patch("exastro_cdk.core.engine.fetch_access_token", return_value="tok"),
            patch(
                "exastro_cdk.core.engine.ITAClient", return_value=mock_client
            ) as patched_client,
        ):
            engine._sync_initial_ita_structure(manifest_no_ws, _DUMMY_CONFIG)

        _, kwargs = patched_client.call_args
        assert kwargs["workspace_id"] == "test-ws"  # config の値

    def test_http_error_on_first_movement_continues_to_next(
        self, temp_project_dir: Path
    ) -> None:
        """1件目の登録が HTTPError でも、2件目以降の create_movement が呼ばれる."""
        manifest = ManifestModel(
            workspace_id="test-workspace",
            conductor=ConductorModel(name="Test Flow"),
            movements=[
                MovementModel(name="os_setup", orchestrator="ansible_role"),
                MovementModel(name="apache_install", orchestrator="ansible_role"),
            ],
        )
        engine = CDKEngine(temp_project_dir)
        mock_client = MagicMock()
        mock_client.create_movement.side_effect = [
            requests.HTTPError("499"),
            "movement-id-2",
        ]

        with (
            patch("exastro_cdk.core.engine.fetch_access_token", return_value="tok"),
            patch("exastro_cdk.core.engine.ITAClient", return_value=mock_client),
        ):
            engine._sync_initial_ita_structure(manifest, _DUMMY_CONFIG)

        assert mock_client.create_movement.call_count == 2

    def test_conductor_skipped_when_any_movement_fails(
        self, temp_project_dir: Path, mock_manifest: ManifestModel
    ) -> None:
        """登録失敗の Movement があれば create_conductor は呼ばれない."""
        engine = CDKEngine(temp_project_dir)
        mock_client = MagicMock()
        mock_client.create_movement.side_effect = requests.HTTPError("499")

        with (
            patch("exastro_cdk.core.engine.fetch_access_token", return_value="tok"),
            patch("exastro_cdk.core.engine.ITAClient", return_value=mock_client),
        ):
            engine._sync_initial_ita_structure(mock_manifest, _DUMMY_CONFIG)

        mock_client.create_conductor.assert_not_called()

    def test_conductor_called_when_all_movements_succeed(
        self, temp_project_dir: Path, mock_manifest: ManifestModel
    ) -> None:
        """全 Movement が成功すれば create_conductor が呼ばれる."""
        engine = CDKEngine(temp_project_dir)
        mock_client = MagicMock()
        mock_client.create_movement.return_value = "mock-movement-id"
        mock_client.create_conductor.return_value = "mock-conductor-id"

        with (
            patch("exastro_cdk.core.engine.fetch_access_token", return_value="tok"),
            patch("exastro_cdk.core.engine.ITAClient", return_value=mock_client),
        ):
            engine._sync_initial_ita_structure(mock_manifest, _DUMMY_CONFIG)

        mock_client.create_conductor.assert_called_once()

    def test_fetch_access_token_called_with_config_values(
        self, temp_project_dir: Path, mock_manifest: ManifestModel
    ) -> None:
        """fetch_access_token が config の値で呼ばれる."""
        engine = CDKEngine(temp_project_dir)
        mock_client = MagicMock()
        mock_client.create_movement.return_value = "mock-movement-id"
        mock_client.create_conductor.return_value = "mock-conductor-id"

        with (
            patch(
                "exastro_cdk.core.engine.fetch_access_token", return_value="tok"
            ) as mock_fetch,
            patch("exastro_cdk.core.engine.ITAClient", return_value=mock_client),
        ):
            engine._sync_initial_ita_structure(mock_manifest, _DUMMY_CONFIG)

        mock_fetch.assert_called_once_with(
            _DUMMY_CONFIG.base_url,
            _DUMMY_CONFIG.organization,
            _DUMMY_CONFIG.refresh_token,
        )

    def test_skips_movement_with_existing_movement_id(
        self, temp_project_dir: Path
    ) -> None:
        """movement_id が設定済みの Movement に対して create_movement は呼ばれない."""
        manifest = ManifestModel(
            workspace_id="test-workspace",
            conductor=ConductorModel(name="Test Flow"),
            movements=[
                MovementModel(
                    name="os_setup",
                    orchestrator="ansible_role",
                    movement_id="existing-uuid",
                ),
            ],
        )
        engine = CDKEngine(temp_project_dir)
        mock_client = MagicMock()
        mock_client.create_conductor.return_value = "mock-conductor-id"

        with (
            patch("exastro_cdk.core.engine.fetch_access_token", return_value="tok"),
            patch("exastro_cdk.core.engine.ITAClient", return_value=mock_client),
        ):
            engine._sync_initial_ita_structure(manifest, _DUMMY_CONFIG)

        mock_client.create_movement.assert_not_called()

    def test_partial_skip_registers_only_new_movements(
        self, temp_project_dir: Path
    ) -> None:
        """movement_id 設定済みの Movement はスキップされ、未設定分のみ登録される."""
        manifest = ManifestModel(
            workspace_id="test-workspace",
            conductor=ConductorModel(name="Test Flow"),
            movements=[
                MovementModel(
                    name="os_setup",
                    orchestrator="ansible_role",
                    movement_id="existing-uuid",
                ),
                MovementModel(name="apache_install", orchestrator="ansible_role"),
            ],
        )
        engine = CDKEngine(temp_project_dir)
        mock_client = MagicMock()
        mock_client.create_movement.return_value = "new-uuid"
        mock_client.create_conductor.return_value = "mock-conductor-id"

        with (
            patch("exastro_cdk.core.engine.fetch_access_token", return_value="tok"),
            patch("exastro_cdk.core.engine.ITAClient", return_value=mock_client),
        ):
            engine._sync_initial_ita_structure(manifest, _DUMMY_CONFIG)

        assert mock_client.create_movement.call_count == 1
        assert mock_client.create_movement.call_args == call(manifest.movements[1])

    def test_skips_conductor_when_conductor_id_already_set(
        self, temp_project_dir: Path
    ) -> None:
        """conductor_id が設定済みなら create_conductor は呼ばれない."""
        manifest = ManifestModel(
            workspace_id="test-workspace",
            conductor=ConductorModel(
                name="Test Flow", conductor_id="existing-conductor-id"
            ),
            movements=[
                MovementModel(
                    name="os_setup",
                    orchestrator="ansible_role",
                    movement_id="existing-uuid",
                ),
            ],
        )
        engine = CDKEngine(temp_project_dir)
        mock_client = MagicMock()

        with (
            patch("exastro_cdk.core.engine.fetch_access_token", return_value="tok"),
            patch("exastro_cdk.core.engine.ITAClient", return_value=mock_client),
        ):
            engine._sync_initial_ita_structure(manifest, _DUMMY_CONFIG)

        mock_client.create_conductor.assert_not_called()


class TestRunInitProcessStage2:
    """run_init_process Stage2 の統合テスト."""

    def test_stage2_calls_sync_ita(self, temp_project_dir: Path) -> None:
        """manifest.yaml が存在する場合、_sync_initial_ita_structure が呼ばれる."""
        # manifest.yaml を事前に作成 (Stage2 の前提条件)
        manifest_content = """\
workspace_id: test-ws
conductor:
  name: Test Conductor
  description: テスト
movements:
  - name: role_a
    description: Role A
    orchestrator: ansible_legacy
"""
        (temp_project_dir / "manifest.yaml").write_text(
            manifest_content, encoding="utf-8"
        )

        engine = CDKEngine(temp_project_dir)
        dummy_config = _DUMMY_CONFIG

        with (
            patch("exastro_cdk.core.engine.load_config", return_value=dummy_config),
            patch.object(engine, "_sync_initial_ita_structure") as mock_sync,
        ):
            engine.run_init_process()

        mock_sync.assert_called_once()
        manifest_arg: ManifestModel = mock_sync.call_args.args[0]
        assert manifest_arg.workspace_id == "test-ws"
        assert len(manifest_arg.movements) == 1
        assert manifest_arg.movements[0].name == "role_a"


class TestLoadAndValidate:
    """_load_and_validate のテスト."""

    def test_loads_minimal_manifest(self, temp_project_dir: Path) -> None:
        """movements/conductor なしの最小 manifest を正常にロードできる."""
        manifest_content = "workspace_id: minimal-ws\n"
        manifest_path = temp_project_dir / "manifest.yaml"
        manifest_path.write_text(manifest_content, encoding="utf-8")

        engine = CDKEngine(temp_project_dir)
        result = engine._load_and_validate(manifest_path)

        assert result.workspace_id == "minimal-ws"
        assert result.movements == []
        assert isinstance(result.conductor, ConductorModel)
        assert result.conductor.name == "Default Conductor"

    def test_missing_orchestrator_raises_error(self, temp_project_dir: Path) -> None:
        """Orchestrator が未指定の Movement はロード時に TypeError が発生する."""
        manifest_content = """\
workspace_id: ws-1
movements:
  - name: my_role
    description: テスト
"""
        manifest_path = temp_project_dir / "manifest.yaml"
        manifest_path.write_text(manifest_content, encoding="utf-8")

        engine = CDKEngine(temp_project_dir)
        with pytest.raises(TypeError, match="orchestrator"):
            engine._load_and_validate(manifest_path)

    def test_uses_default_host_specific_format(self, temp_project_dir: Path) -> None:
        """host_specific_format 未指定の Movement はデフォルト値 'IP' になる."""
        manifest_content = """\
workspace_id: ws-1
movements:
  - name: my_role
    orchestrator: ansible_role
"""
        manifest_path = temp_project_dir / "manifest.yaml"
        manifest_path.write_text(manifest_content, encoding="utf-8")

        engine = CDKEngine(temp_project_dir)
        result = engine._load_and_validate(manifest_path)

        assert result.movements[0].host_specific_format == "IP"

    def test_loads_multiple_movements(self, temp_project_dir: Path) -> None:
        """複数の Movement を正しくロードできる."""
        manifest_content = """\
workspace_id: ws-multi
movements:
  - name: role_a
    orchestrator: ansible_legacy
  - name: role_b
    orchestrator: ansible_role
  - name: role_c
    orchestrator: terraform_cloud_ep
"""
        manifest_path = temp_project_dir / "manifest.yaml"
        manifest_path.write_text(manifest_content, encoding="utf-8")

        engine = CDKEngine(temp_project_dir)
        result = engine._load_and_validate(manifest_path)

        assert len(result.movements) == 3
        assert result.movements[0].name == "role_a"
        assert result.movements[1].orchestrator == "ansible_role"
        assert result.movements[2].orchestrator == "terraform_cloud_ep"

    def test_loads_playbook_bindings(self, temp_project_dir: Path) -> None:
        """ansible_legacy Movement の playbooks が PlaybookBindingModel としてロードされる."""
        manifest_content = """\
workspace_id: ws-1
movements:
  - name: os_setup
    orchestrator: ansible_legacy
    playbooks:
      - item_no: 10
        item_name: site.yml
        include_order: 1
      - item_no: 20
        item_name: setup.yml
        include_order: 2
        description: OS 設定
"""
        manifest_path = temp_project_dir / "manifest.yaml"
        manifest_path.write_text(manifest_content, encoding="utf-8")

        engine = CDKEngine(temp_project_dir)
        result = engine._load_and_validate(manifest_path)

        pb = result.movements[0].playbooks
        assert len(pb) == 2
        assert pb[0].item_no == 10
        assert pb[0].item_name == "site.yml"
        assert pb[0].include_order == 1
        assert pb[1].description == "OS 設定"

    def test_loads_role_bindings(self, temp_project_dir: Path) -> None:
        """ansible_role Movement の roles が RoleBindingModel としてロードされる."""
        manifest_content = """\
workspace_id: ws-1
movements:
  - name: apache_install
    orchestrator: ansible_role
    roles:
      - item_no: 5
        item_name: ansible_role_apache
        include_order: 1
"""
        manifest_path = temp_project_dir / "manifest.yaml"
        manifest_path.write_text(manifest_content, encoding="utf-8")

        engine = CDKEngine(temp_project_dir)
        result = engine._load_and_validate(manifest_path)

        roles = result.movements[0].roles
        assert len(roles) == 1
        assert roles[0].item_no == 5
        assert roles[0].item_name == "ansible_role_apache"


class TestRunInitProcessWithExternalManifest:
    """`--manifest` オプション（外部 manifest）を使った run_init_process のテスト."""

    def test_copies_external_manifest_to_project_dir(
        self, temp_project_dir: Path, tmp_path: Path
    ) -> None:
        """外部 manifest が指定された場合、プロジェクトディレクトリにコピーされる."""
        external_manifest = tmp_path / "external_manifest.yaml"
        external_manifest.write_text(
            "workspace_id: ext-ws\nconductor: {}\nmovements: []\n", encoding="utf-8"
        )

        engine = CDKEngine(temp_project_dir)
        with (
            patch("exastro_cdk.core.engine.load_config", return_value=_DUMMY_CONFIG),
            patch.object(engine, "_sync_initial_ita_structure"),
        ):
            engine.run_init_process(manifest_path=external_manifest)

        copied = temp_project_dir / "manifest.yaml"
        assert copied.exists()
        assert "ext-ws" in copied.read_text(encoding="utf-8")

    def test_external_manifest_triggers_stage2(
        self, temp_project_dir: Path, tmp_path: Path
    ) -> None:
        """外部 manifest 指定時は Stage 2（ITA 登録）まで実行される."""
        external_manifest = tmp_path / "ext.yaml"
        external_manifest.write_text(
            "workspace_id: ext-ws\nconductor: {}\nmovements: []\n", encoding="utf-8"
        )

        engine = CDKEngine(temp_project_dir)
        with (
            patch("exastro_cdk.core.engine.load_config", return_value=_DUMMY_CONFIG),
            patch.object(engine, "_sync_initial_ita_structure") as mock_sync,
        ):
            engine.run_init_process(manifest_path=external_manifest)

        mock_sync.assert_called_once()


class TestLoadConfig:
    """load_config のテスト."""

    def test_loads_all_env_vars(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """環境変数がすべて揃っている場合、ExastroConfig が正しく返る."""
        monkeypatch.setenv("EXASTRO_BASE_URL", "http://test:80")
        monkeypatch.setenv("EXASTRO_ORGANIZATION", "my-org")
        monkeypatch.setenv("EXASTRO_WORKSPACE", "my-ws")
        monkeypatch.setenv("REFRESH_TOKEN", "my-token")

        config = load_config()

        assert config.base_url == "http://test:80"
        assert config.organization == "my-org"
        assert config.workspace == "my-ws"
        assert config.refresh_token == "my-token"

    @pytest.mark.parametrize(
        "missing_var",
        [
            "EXASTRO_BASE_URL",
            "EXASTRO_ORGANIZATION",
            "EXASTRO_WORKSPACE",
            "REFRESH_TOKEN",
        ],
    )
    def test_missing_env_var_raises_configuration_error(
        self, monkeypatch: pytest.MonkeyPatch, missing_var: str
    ) -> None:
        """必須環境変数が欠けていると ConfigurationError が発生する."""
        all_vars = {
            "EXASTRO_BASE_URL": "http://test:80",
            "EXASTRO_ORGANIZATION": "my-org",
            "EXASTRO_WORKSPACE": "my-ws",
            "REFRESH_TOKEN": "my-token",
        }
        for k, v in all_vars.items():
            monkeypatch.setenv(k, v)
        monkeypatch.delenv(missing_var)

        with pytest.raises(ConfigurationError, match=missing_var):
            load_config()

    def test_empty_env_var_raises_configuration_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """空文字の環境変数も未設定とみなして ConfigurationError が発生する."""
        monkeypatch.setenv("EXASTRO_BASE_URL", "")
        monkeypatch.setenv("EXASTRO_ORGANIZATION", "my-org")
        monkeypatch.setenv("EXASTRO_WORKSPACE", "my-ws")
        monkeypatch.setenv("REFRESH_TOKEN", "my-token")

        with pytest.raises(ConfigurationError, match="EXASTRO_BASE_URL"):
            load_config()


class TestWriteManifest:
    """_write_manifest のテスト."""

    def test_writes_movement_id_to_yaml(self, temp_project_dir: Path) -> None:
        """movement_id が manifest.yaml に書き込まれる."""
        manifest = ManifestModel(
            workspace_id="test-ws",
            movements=[
                MovementModel(
                    name="role_a", orchestrator="ansible_role", movement_id="uuid-001"
                )
            ],
        )
        CDKEngine(temp_project_dir)._write_manifest(manifest)
        content = (temp_project_dir / "manifest.yaml").read_text(encoding="utf-8")
        assert "uuid-001" in content

    def test_omits_none_movement_id(self, temp_project_dir: Path) -> None:
        """movement_id が None の場合、YAML には出力されない."""
        manifest = ManifestModel(
            workspace_id="test-ws",
            movements=[
                MovementModel(
                    name="role_a", orchestrator="ansible_role", movement_id=None
                )
            ],
        )
        CDKEngine(temp_project_dir)._write_manifest(manifest)
        content = (temp_project_dir / "manifest.yaml").read_text(encoding="utf-8")
        assert "movement_id" not in content

    def test_omits_none_conductor_id(self, temp_project_dir: Path) -> None:
        """conductor_id が None の場合、YAML には出力されない."""
        manifest = ManifestModel(
            workspace_id="test-ws",
            conductor=ConductorModel(name="c", conductor_id=None),
            movements=[],
        )
        CDKEngine(temp_project_dir)._write_manifest(manifest)
        content = (temp_project_dir / "manifest.yaml").read_text(encoding="utf-8")
        assert "conductor_id" not in content

    def test_roundtrip_preserves_ids(self, temp_project_dir: Path) -> None:
        """書き戻し→再ロードで movement_id と conductor_id が復元される."""
        engine = CDKEngine(temp_project_dir)
        manifest = ManifestModel(
            workspace_id="test-ws",
            conductor=ConductorModel(name="c", conductor_id="c-uuid"),
            movements=[
                MovementModel(
                    name="role_a", orchestrator="ansible_role", movement_id="m-uuid"
                )
            ],
        )
        engine._write_manifest(manifest)
        reloaded = engine._load_and_validate(temp_project_dir / "manifest.yaml")
        assert reloaded.movements[0].movement_id == "m-uuid"
        assert reloaded.conductor.conductor_id == "c-uuid"

    def test_omits_empty_playbooks(self, temp_project_dir: Path) -> None:
        """Playbooks が空リストの場合、YAML には出力されない."""
        manifest = ManifestModel(
            workspace_id="test-ws",
            movements=[
                MovementModel(
                    name="role_a", orchestrator="ansible_legacy", playbooks=[]
                )
            ],
        )
        CDKEngine(temp_project_dir)._write_manifest(manifest)
        content = (temp_project_dir / "manifest.yaml").read_text(encoding="utf-8")
        assert "playbooks" not in content

    def test_roundtrip_preserves_playbooks(self, temp_project_dir: Path) -> None:
        """Playbooks フィールドが書き戻し→再ロードで正しく復元される."""
        engine = CDKEngine(temp_project_dir)
        manifest = ManifestModel(
            workspace_id="test-ws",
            movements=[
                MovementModel(
                    name="role_a",
                    orchestrator="ansible_legacy",
                    playbooks=[
                        PlaybookBindingModel(
                            item_no=10, item_name="site.yml", include_order=1
                        ),
                        PlaybookBindingModel(
                            item_no=20, item_name="setup.yml", include_order=2
                        ),
                    ],
                )
            ],
        )
        engine._write_manifest(manifest)
        reloaded = engine._load_and_validate(temp_project_dir / "manifest.yaml")
        pb = reloaded.movements[0].playbooks
        assert len(pb) == 2
        assert pb[0].item_no == 10
        assert pb[0].item_name == "site.yml"
        assert pb[1].include_order == 2


class TestRunSyncProcess:
    """run_sync_process のテスト."""

    def _write_manifest_yaml(self, path: Path, content: str) -> None:
        (path / "manifest.yaml").write_text(content, encoding="utf-8")

    def test_raises_when_manifest_not_found(self, temp_project_dir: Path) -> None:
        """manifest.yaml が存在しない場合 FileNotFoundError が発生する."""
        engine = CDKEngine(temp_project_dir)
        with pytest.raises(FileNotFoundError):
            engine.run_sync_process()

    def test_dry_run_does_not_call_ita(self, temp_project_dir: Path) -> None:
        """--dry-run 時は ITA への変更が行われない."""
        self._write_manifest_yaml(
            temp_project_dir,
            "workspace_id: ws\nconductor:\n  name: C\nmovements:\n  - name: m1\n    orchestrator: ansible_role\n",
        )
        engine = CDKEngine(temp_project_dir)
        with patch.object(engine, "_sync_initial_ita_structure") as mock_sync:
            engine.run_sync_process(dry_run=True)
        mock_sync.assert_not_called()

    def test_no_changes_skips_ita_call(self, temp_project_dir: Path) -> None:
        """全リソースが登録済みなら ITA を呼ばない."""
        self._write_manifest_yaml(
            temp_project_dir,
            "workspace_id: ws\nconductor:\n  name: C\n  conductor_id: c-uuid\nmovements:\n  - name: m1\n    orchestrator: ansible_role\n    movement_id: m-uuid\n",
        )
        engine = CDKEngine(temp_project_dir)
        with patch.object(engine, "_sync_initial_ita_structure") as mock_sync:
            engine.run_sync_process(yes=True)
        mock_sync.assert_not_called()

    def test_yes_skips_confirmation_and_calls_ita(self, temp_project_dir: Path) -> None:
        """yes=True 時は確認なしで ITA が呼ばれる."""
        self._write_manifest_yaml(
            temp_project_dir,
            "workspace_id: ws\nconductor:\n  name: C\nmovements:\n  - name: m1\n    orchestrator: ansible_role\n",
        )
        engine = CDKEngine(temp_project_dir)
        with (
            patch.object(engine, "_sync_initial_ita_structure") as mock_sync,
            patch("exastro_cdk.core.engine.load_config", return_value=_DUMMY_CONFIG),
            patch("typer.confirm") as mock_confirm,
        ):
            engine.run_sync_process(yes=True)

        mock_sync.assert_called_once()
        mock_confirm.assert_not_called()

    def test_aborts_when_user_declines_confirmation(
        self, temp_project_dir: Path
    ) -> None:
        """確認プロンプトで拒否した場合は ITA を呼ばない."""
        self._write_manifest_yaml(
            temp_project_dir,
            "workspace_id: ws\nconductor:\n  name: C\nmovements:\n  - name: m1\n    orchestrator: ansible_role\n",
        )
        engine = CDKEngine(temp_project_dir)
        with (
            patch.object(engine, "_sync_initial_ita_structure") as mock_sync,
            patch("typer.confirm", return_value=False),
        ):
            engine.run_sync_process(yes=False)

        mock_sync.assert_not_called()

    def test_applies_when_confirmed(self, temp_project_dir: Path) -> None:
        """確認プロンプトで承認した場合は ITA が呼ばれる."""
        self._write_manifest_yaml(
            temp_project_dir,
            "workspace_id: ws\nconductor:\n  name: C\nmovements:\n  - name: m1\n    orchestrator: ansible_role\n",
        )
        engine = CDKEngine(temp_project_dir)
        with (
            patch.object(engine, "_sync_initial_ita_structure") as mock_sync,
            patch("exastro_cdk.core.engine.load_config", return_value=_DUMMY_CONFIG),
            patch("typer.confirm", return_value=True),
        ):
            engine.run_sync_process(yes=False)

        mock_sync.assert_called_once()

    def test_uses_specified_manifest_path(
        self, temp_project_dir: Path, tmp_path: Path
    ) -> None:
        """--manifest で指定したパスのファイルを読み込む."""
        external = tmp_path / "external.yaml"
        external.write_text(
            "workspace_id: ext-ws\nconductor:\n  name: EC\n  conductor_id: c-uuid\nmovements:\n  - name: em1\n    orchestrator: ansible_role\n    movement_id: m-uuid\n",
            encoding="utf-8",
        )
        engine = CDKEngine(temp_project_dir)
        with patch.object(engine, "_sync_initial_ita_structure") as mock_sync:
            engine.run_sync_process(manifest_path=external, yes=True)
        # 全 ID 設定済みなので呼ばれない
        mock_sync.assert_not_called()


class TestSyncWritesBackManifest:
    """_sync_initial_ita_structure による manifest.yaml 書き戻しのテスト."""

    def test_writes_movement_id_to_manifest_yaml(
        self, temp_project_dir: Path, mock_manifest: ManifestModel
    ) -> None:
        """ITA登録後に movement_id が manifest.yaml に書き込まれる."""
        engine = CDKEngine(temp_project_dir)
        mock_client = MagicMock()
        mock_client.create_movement.return_value = "new-uuid"
        mock_client.create_conductor.return_value = "mock-conductor-id"

        with (
            patch("exastro_cdk.core.engine.fetch_access_token", return_value="tok"),
            patch("exastro_cdk.core.engine.ITAClient", return_value=mock_client),
        ):
            engine._sync_initial_ita_structure(mock_manifest, _DUMMY_CONFIG)

        content = (temp_project_dir / "manifest.yaml").read_text(encoding="utf-8")
        assert "new-uuid" in content

    def test_writes_partial_ids_when_some_movements_fail(
        self, temp_project_dir: Path
    ) -> None:
        """一部の Movement 登録が失敗しても、成功分の movement_id は書き込まれる."""
        manifest = ManifestModel(
            workspace_id="test-ws",
            conductor=ConductorModel(name="c"),
            movements=[
                MovementModel(name="os_setup", orchestrator="ansible_role"),
                MovementModel(name="apache_install", orchestrator="ansible_role"),
            ],
        )
        engine = CDKEngine(temp_project_dir)
        mock_client = MagicMock()
        mock_client.create_movement.side_effect = [
            requests.HTTPError("499"),
            "success-uuid",
        ]

        with (
            patch("exastro_cdk.core.engine.fetch_access_token", return_value="tok"),
            patch("exastro_cdk.core.engine.ITAClient", return_value=mock_client),
        ):
            engine._sync_initial_ita_structure(manifest, _DUMMY_CONFIG)

        content = (temp_project_dir / "manifest.yaml").read_text(encoding="utf-8")
        assert "success-uuid" in content
