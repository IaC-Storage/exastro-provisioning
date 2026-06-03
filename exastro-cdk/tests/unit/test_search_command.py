# tests/unit/test_search_command.py
from pathlib import Path
from unittest.mock import patch

import yaml  # type: ignore[import-untyped]
from typer.testing import CliRunner

from exastro_cdk.main import app

runner = CliRunner()

_MOCK_MOVEMENTS = [
    {
        "movement_id": "uuid-nginx-001",
        "movement_name": "ansible_role_OS-RH_setup_nginx",
        "remarks": "Nginx のインストール",
    },
    {
        "movement_id": "uuid-nginx-ssl-002",
        "movement_name": "ansible_role_OS-RH_setup_nginx_ssl",
        "remarks": "Nginx SSL 設定",
    },
    {
        "movement_id": "uuid-apache-003",
        "movement_name": "ansible_role_OS-RH_setup_apache",
        "remarks": "Apache のインストール",
    },
]

_ENV_PATCH = {
    "EXASTRO_BASE_URL": "http://localhost:30080",
    "EXASTRO_ORGANIZATION": "test-org",
    "EXASTRO_WORKSPACE": "test-ws",
    "REFRESH_TOKEN": "dummy-token",
}

# 全テストで共通の --orchestrator 引数
_ORCHESTRATOR_ARGS = ["--orchestrator", "ansible_role"]


class TestSearchMovementNoInteractive:
    """search movement --no-interactive モードのテスト."""

    def test_displays_results(self, tmp_path: Path) -> None:
        """検索結果が番号付きで表示される."""
        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_movements.return_value = _MOCK_MOVEMENTS

            result = runner.invoke(
                app,
                [
                    "search",
                    "movement",
                    "nginx",
                    "--no-interactive",
                    *_ORCHESTRATOR_ARGS,
                ],
            )

        assert result.exit_code == 0
        assert "ansible_role_OS-RH_setup_nginx" in result.output
        assert "ansible_role_OS-RH_setup_nginx_ssl" in result.output
        assert "[1]" in result.output
        assert "[2]" in result.output

    def test_shows_zero_results_message(self) -> None:
        """0件のとき該当メッセージが表示される."""
        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_movements.return_value = []

            result = runner.invoke(
                app,
                [
                    "search",
                    "movement",
                    "nonexistent",
                    "--no-interactive",
                    *_ORCHESTRATOR_ARGS,
                ],
            )

        assert result.exit_code == 0
        assert "0件" in result.output

    def test_limit_is_passed_to_client(self) -> None:
        """--limit オプションが search_movements に渡される."""
        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_movements.return_value = []

            runner.invoke(
                app,
                [
                    "search",
                    "movement",
                    "nginx",
                    "--no-interactive",
                    "--limit",
                    "5",
                    *_ORCHESTRATOR_ARGS,
                ],
            )

        mock_ita.return_value.search_movements.assert_called_once_with(
            "nginx", orchestrator="ansible_role", limit=5
        )

    def test_orchestrator_is_passed_to_client(self) -> None:
        """--orchestrator が search_movements の orchestrator 引数に渡される."""
        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_movements.return_value = []

            runner.invoke(
                app,
                [
                    "search",
                    "movement",
                    "--no-interactive",
                    "--orchestrator",
                    "ansible_legacy",
                ],
            )

        mock_ita.return_value.search_movements.assert_called_once_with(
            "", orchestrator="ansible_legacy", limit=20
        )

    def test_invalid_orchestrator_exits_with_error(self) -> None:
        """無効な --orchestrator を指定するとエラー終了する."""
        with patch.dict("os.environ", _ENV_PATCH):
            result = runner.invoke(
                app,
                [
                    "search",
                    "movement",
                    "--no-interactive",
                    "--orchestrator",
                    "invalid_type",
                ],
            )

        assert result.exit_code != 0
        assert "無効" in result.output


class TestSearchMovementOrchestratorPrompt:
    """--orchestrator 省略時の対話プロンプトのテスト."""

    def test_prompts_orchestrator_when_omitted(self) -> None:
        """--orchestrator を省略すると選択肢を提示して入力を待つ."""
        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_movements.return_value = []

            # 選択番号 "2" (ansible_legacy) を入力 → さらに Enter でスキップ
            result = runner.invoke(
                app,
                ["search", "movement", "nginx", "--no-interactive"],
                input="2\n",
            )

        assert result.exit_code == 0
        mock_ita.return_value.search_movements.assert_called_once_with(
            "nginx", orchestrator="ansible_legacy", limit=20
        )

    def test_invalid_selection_in_prompt_exits_with_error(self) -> None:
        """オーケストレータ選択で範囲外の番号を入力するとエラー終了する."""
        with patch.dict("os.environ", _ENV_PATCH):
            result = runner.invoke(
                app,
                ["search", "movement", "--no-interactive"],
                input="99\n",
            )

        assert result.exit_code != 0
        assert "無効" in result.output


class TestSearchMovementInteractive:
    """対話モードでの manifest.yaml 更新テスト."""

    def _make_manifest(self, tmp_path: Path, movements: list | None = None) -> Path:
        manifest = tmp_path / "manifest.yaml"
        data = {"workspace_id": "test-ws", "movements": movements or []}
        manifest.write_text(
            yaml.dump(data, allow_unicode=True, default_flow_style=False),
            encoding="utf-8",
        )
        return manifest

    def test_selected_movements_are_appended(self, tmp_path: Path) -> None:
        """選択した Movement が manifest.yaml の movements に追記される."""
        manifest = self._make_manifest(tmp_path)

        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_movements.return_value = _MOCK_MOVEMENTS
            result = runner.invoke(
                app,
                [
                    "search",
                    "movement",
                    "nginx",
                    "--manifest",
                    str(manifest),
                    *_ORCHESTRATOR_ARGS,
                ],
                input="1,2\n",
            )

        assert result.exit_code == 0
        written = yaml.safe_load(manifest.read_text(encoding="utf-8"))
        by_name = {m["name"]: m for m in written["movements"]}
        assert "ansible_role_OS-RH_setup_nginx" in by_name
        assert "ansible_role_OS-RH_setup_nginx_ssl" in by_name
        assert (
            by_name["ansible_role_OS-RH_setup_nginx"]["movement_id"] == "uuid-nginx-001"
        )
        assert (
            by_name["ansible_role_OS-RH_setup_nginx_ssl"]["movement_id"]
            == "uuid-nginx-ssl-002"
        )

    def test_movement_id_written_to_manifest(self, tmp_path: Path) -> None:
        """APIレスポンスの movement_id が manifest.yaml に書き出される."""
        manifest = self._make_manifest(tmp_path)

        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_movements.return_value = _MOCK_MOVEMENTS
            result = runner.invoke(
                app,
                [
                    "search",
                    "movement",
                    "nginx",
                    "--manifest",
                    str(manifest),
                    *_ORCHESTRATOR_ARGS,
                ],
                input="1\n",
            )

        assert result.exit_code == 0
        written = yaml.safe_load(manifest.read_text(encoding="utf-8"))
        entry = written["movements"][0]
        assert entry["movement_id"] == "uuid-nginx-001"

    def test_movement_id_absent_when_not_in_api_response(self, tmp_path: Path) -> None:
        """APIレスポンスに movement_id がない場合は manifest.yaml に movement_id フィールドを書かない."""
        manifest = self._make_manifest(tmp_path)
        movements_without_id = [{"movement_name": "ansible_role_no_id", "remarks": ""}]

        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_movements.return_value = movements_without_id
            result = runner.invoke(
                app,
                [
                    "search",
                    "movement",
                    "no_id",
                    "--manifest",
                    str(manifest),
                    *_ORCHESTRATOR_ARGS,
                ],
                input="1\n",
            )

        assert result.exit_code == 0
        written = yaml.safe_load(manifest.read_text(encoding="utf-8"))
        entry = written["movements"][0]
        assert "movement_id" not in entry

    def test_movements_null_in_yaml_does_not_raise(self, tmp_path: Path) -> None:
        """movements: キーが値なし（yaml.safe_load で None）の manifest.yaml でもエラーにならない."""
        manifest = tmp_path / "manifest.yaml"
        manifest.write_text("workspace_id: test-ws\nmovements:\n", encoding="utf-8")

        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_movements.return_value = _MOCK_MOVEMENTS
            result = runner.invoke(
                app,
                [
                    "search",
                    "movement",
                    "nginx",
                    "--manifest",
                    str(manifest),
                    *_ORCHESTRATOR_ARGS,
                ],
                input="1\n",
            )

        assert result.exit_code == 0
        written = yaml.safe_load(manifest.read_text(encoding="utf-8"))
        names = [m["name"] for m in written["movements"]]
        assert "ansible_role_OS-RH_setup_nginx" in names

    def test_orchestrator_written_to_manifest(self, tmp_path: Path) -> None:
        """追記された Movement に orchestrator フィールドが書き込まれる."""
        manifest = self._make_manifest(tmp_path)

        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_movements.return_value = _MOCK_MOVEMENTS
            runner.invoke(
                app,
                [
                    "search",
                    "movement",
                    "nginx",
                    "--manifest",
                    str(manifest),
                    "--orchestrator",
                    "ansible_legacy",
                ],
                input="1\n",
            )

        written = yaml.safe_load(manifest.read_text(encoding="utf-8"))
        assert written["movements"][0]["orchestrator"] == "ansible_legacy"

    def test_duplicate_movement_is_skipped(self, tmp_path: Path) -> None:
        """既存 Movement と重複するものはスキップされて警告表示される."""
        manifest = self._make_manifest(
            tmp_path,
            movements=[{"name": "ansible_role_OS-RH_setup_nginx"}],
        )

        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_movements.return_value = _MOCK_MOVEMENTS
            result = runner.invoke(
                app,
                [
                    "search",
                    "movement",
                    "nginx",
                    "--manifest",
                    str(manifest),
                    *_ORCHESTRATOR_ARGS,
                ],
                input="1\n",
            )

        assert result.exit_code == 0
        assert "skip" in result.output.lower() or "既に" in result.output
        written = yaml.safe_load(manifest.read_text(encoding="utf-8"))
        assert len(written["movements"]) == 1

    def test_enter_skip_does_not_modify_manifest(self, tmp_path: Path) -> None:
        """Enter（空入力）でスキップすると manifest.yaml は変更されない."""
        manifest = self._make_manifest(tmp_path)
        original = manifest.read_text(encoding="utf-8")

        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_movements.return_value = _MOCK_MOVEMENTS
            result = runner.invoke(
                app,
                [
                    "search",
                    "movement",
                    "nginx",
                    "--manifest",
                    str(manifest),
                    *_ORCHESTRATOR_ARGS,
                ],
                input="\n",
            )

        assert result.exit_code == 0
        assert manifest.read_text(encoding="utf-8") == original

    def test_out_of_range_number_is_warned(self, tmp_path: Path) -> None:
        """範囲外の番号は警告され、有効な番号のみ追記される."""
        manifest = self._make_manifest(tmp_path)

        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_movements.return_value = _MOCK_MOVEMENTS
            result = runner.invoke(
                app,
                [
                    "search",
                    "movement",
                    "nginx",
                    "--manifest",
                    str(manifest),
                    *_ORCHESTRATOR_ARGS,
                ],
                input="1,99\n",
            )

        assert result.exit_code == 0
        assert "範囲外" in result.output
        written = yaml.safe_load(manifest.read_text(encoding="utf-8"))
        names = [m["name"] for m in written["movements"]]
        assert "ansible_role_OS-RH_setup_nginx" in names
        assert len(names) == 1


class TestSearchMovementITAClientInit:
    """ITAClient の初期化パラメータのテスト."""

    def test_ita_client_receives_correct_params(self) -> None:
        """ITAClient が config の値で初期化される."""
        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="my-token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_movements.return_value = []
            runner.invoke(
                app, ["search", "movement", "--no-interactive", *_ORCHESTRATOR_ARGS]
            )

        mock_ita.assert_called_once_with(
            base_url="http://localhost:30080",
            organization_id="test-org",
            workspace_id="test-ws",
            access_token="my-token",
        )


_MOCK_PLAYBOOKS = [
    {"playbook_name": "apache-install.yml", "uuid": "pb-uuid-001"},
    {"playbook_name": "apache-config.yml", "uuid": "pb-uuid-002"},
    {"playbook_name": "nginx-install.yml", "uuid": "pb-uuid-003"},
]


def _make_legacy_manifest(
    tmp_path: Path,
    playbooks: list | None = None,
    extra_movements: list | None = None,
) -> Path:
    manifest = tmp_path / "manifest.yaml"
    legacy_movement: dict = {"name": "os_setup", "orchestrator": "ansible_legacy"}
    if playbooks is not None:
        legacy_movement["playbooks"] = playbooks
    movements = [legacy_movement] + (extra_movements or [])
    data = {"workspace_id": "test-ws", "movements": movements}
    manifest.write_text(
        yaml.dump(data, allow_unicode=True, default_flow_style=False),
        encoding="utf-8",
    )
    return manifest


class TestSearchPlaybookNoInteractive:
    """search playbook --no-interactive モードのテスト."""

    def test_displays_results(self, tmp_path: Path) -> None:
        """検索結果が番号付きで表示される."""
        manifest = _make_legacy_manifest(tmp_path)

        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_playbooks.return_value = _MOCK_PLAYBOOKS
            result = runner.invoke(
                app,
                [
                    "search",
                    "playbook",
                    "apache",
                    "--no-interactive",
                    "--movement",
                    "os_setup",
                    "--manifest",
                    str(manifest),
                ],
            )

        assert result.exit_code == 0
        assert "apache-install.yml" in result.output
        assert "apache-config.yml" in result.output
        assert "[1]" in result.output
        assert "[2]" in result.output

    def test_shows_zero_results_message(self, tmp_path: Path) -> None:
        """0件のとき該当メッセージが表示される."""
        manifest = _make_legacy_manifest(tmp_path)

        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_playbooks.return_value = []
            result = runner.invoke(
                app,
                [
                    "search",
                    "playbook",
                    "nonexistent",
                    "--no-interactive",
                    "--movement",
                    "os_setup",
                    "--manifest",
                    str(manifest),
                ],
            )

        assert result.exit_code == 0
        assert "0件" in result.output

    def test_limit_is_passed_to_client(self, tmp_path: Path) -> None:
        """--limit オプションが search_playbooks に渡される."""
        manifest = _make_legacy_manifest(tmp_path)

        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_playbooks.return_value = []
            runner.invoke(
                app,
                [
                    "search",
                    "playbook",
                    "apache",
                    "--no-interactive",
                    "--movement",
                    "os_setup",
                    "--manifest",
                    str(manifest),
                    "--limit",
                    "5",
                ],
            )

        # search_playbooks の戻り値に [:limit] を適用しているため呼び出し自体は keyword のみ
        mock_ita.return_value.search_playbooks.assert_called_once_with("apache")

    def test_playbook_help_is_shown(self) -> None:
        """Search playbook --help が表示される."""
        result = runner.invoke(app, ["search", "playbook", "--help"])

        assert result.exit_code == 0
        assert "--movement" in result.output


class TestSearchPlaybookMovementResolution:
    """--movement オプションの解決と検証のテスト."""

    def test_prompts_movement_when_omitted(self, tmp_path: Path) -> None:
        """--movement を省略すると ansible_legacy Movement 一覧から対話選択できる."""
        manifest = _make_legacy_manifest(tmp_path)

        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_playbooks.return_value = []
            # 選択番号 "1" → os_setup を選択 → 結果 0 件で正常終了
            result = runner.invoke(
                app,
                [
                    "search",
                    "playbook",
                    "apache",
                    "--no-interactive",
                    "--manifest",
                    str(manifest),
                ],
                input="1\n",
            )

        assert result.exit_code == 0
        mock_ita.return_value.search_playbooks.assert_called_once_with("apache")

    def test_movement_not_ansible_legacy_exits_with_error(self, tmp_path: Path) -> None:
        """ansible_legacy 以外の Movement を --movement に指定するとエラー終了する."""
        manifest = _make_legacy_manifest(
            tmp_path,
            extra_movements=[{"name": "role_setup", "orchestrator": "ansible_role"}],
        )

        with patch.dict("os.environ", _ENV_PATCH):
            result = runner.invoke(
                app,
                [
                    "search",
                    "playbook",
                    "--no-interactive",
                    "--movement",
                    "role_setup",
                    "--manifest",
                    str(manifest),
                ],
            )

        assert result.exit_code != 0
        assert "ansible_legacy" in result.output

    def test_movement_not_in_manifest_exits_with_error(self, tmp_path: Path) -> None:
        """存在しない Movement 名を --movement に指定するとエラー終了する."""
        manifest = _make_legacy_manifest(tmp_path)

        with patch.dict("os.environ", _ENV_PATCH):
            result = runner.invoke(
                app,
                [
                    "search",
                    "playbook",
                    "--no-interactive",
                    "--movement",
                    "nonexistent",
                    "--manifest",
                    str(manifest),
                ],
            )

        assert result.exit_code != 0
        assert "見つかりません" in result.output

    def test_no_ansible_legacy_in_manifest_exits(self, tmp_path: Path) -> None:
        """ansible_legacy Movement が manifest.yaml にない場合はエラー終了する."""
        manifest = tmp_path / "manifest.yaml"
        data = {
            "workspace_id": "test-ws",
            "movements": [{"name": "role_setup", "orchestrator": "ansible_role"}],
        }
        manifest.write_text(
            yaml.dump(data, allow_unicode=True, default_flow_style=False),
            encoding="utf-8",
        )

        with patch.dict("os.environ", _ENV_PATCH):
            result = runner.invoke(
                app,
                [
                    "search",
                    "playbook",
                    "--no-interactive",
                    "--manifest",
                    str(manifest),
                ],
            )

        assert result.exit_code != 0
        assert "ansible_legacy" in result.output


class TestSearchPlaybookInteractive:
    """対話モードでの manifest.yaml 更新テスト."""

    def test_selected_playbooks_are_appended(self, tmp_path: Path) -> None:
        """選択した Playbook が manifest.yaml の Movement.playbooks に追記される."""
        manifest = _make_legacy_manifest(tmp_path)

        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_playbooks.return_value = _MOCK_PLAYBOOKS
            result = runner.invoke(
                app,
                [
                    "search",
                    "playbook",
                    "apache",
                    "--movement",
                    "os_setup",
                    "--manifest",
                    str(manifest),
                ],
                input="1,2\n",
            )

        assert result.exit_code == 0
        written = yaml.safe_load(manifest.read_text(encoding="utf-8"))
        movement = next(m for m in written["movements"] if m["name"] == "os_setup")
        pb_names = [p["item_name"] for p in movement["playbooks"]]
        assert "apache-install.yml" in pb_names
        assert "apache-config.yml" in pb_names

    def test_include_order_is_auto_incremented(self, tmp_path: Path) -> None:
        """include_order が 1 から自動採番される."""
        manifest = _make_legacy_manifest(tmp_path)

        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_playbooks.return_value = _MOCK_PLAYBOOKS
            runner.invoke(
                app,
                [
                    "search",
                    "playbook",
                    "apache",
                    "--movement",
                    "os_setup",
                    "--manifest",
                    str(manifest),
                ],
                input="1,2\n",
            )

        written = yaml.safe_load(manifest.read_text(encoding="utf-8"))
        movement = next(m for m in written["movements"] if m["name"] == "os_setup")
        orders = [p["include_order"] for p in movement["playbooks"]]
        assert orders == [1, 2]

    def test_include_order_continues_from_existing(self, tmp_path: Path) -> None:
        """既存 Playbook がある場合、include_order は最大値 + 1 から採番される."""
        existing = [{"item_name": "pre-existing.yml", "include_order": 3}]
        manifest = _make_legacy_manifest(tmp_path, playbooks=existing)

        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_playbooks.return_value = _MOCK_PLAYBOOKS
            runner.invoke(
                app,
                [
                    "search",
                    "playbook",
                    "apache",
                    "--movement",
                    "os_setup",
                    "--manifest",
                    str(manifest),
                ],
                input="1\n",
            )

        written = yaml.safe_load(manifest.read_text(encoding="utf-8"))
        movement = next(m for m in written["movements"] if m["name"] == "os_setup")
        new_entry = next(
            p for p in movement["playbooks"] if p["item_name"] == "apache-install.yml"
        )
        assert new_entry["include_order"] == 4

    def test_duplicate_playbook_is_skipped(self, tmp_path: Path) -> None:
        """既存と同名の Playbook はスキップされて警告が表示される."""
        existing = [{"item_name": "apache-install.yml", "include_order": 1}]
        manifest = _make_legacy_manifest(tmp_path, playbooks=existing)

        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_playbooks.return_value = _MOCK_PLAYBOOKS
            result = runner.invoke(
                app,
                [
                    "search",
                    "playbook",
                    "apache",
                    "--movement",
                    "os_setup",
                    "--manifest",
                    str(manifest),
                ],
                input="1\n",
            )

        assert result.exit_code == 0
        assert "skip" in result.output.lower() or "既に" in result.output
        written = yaml.safe_load(manifest.read_text(encoding="utf-8"))
        movement = next(m for m in written["movements"] if m["name"] == "os_setup")
        assert len(movement["playbooks"]) == 1

    def test_enter_skip_does_not_modify_manifest(self, tmp_path: Path) -> None:
        """Enter（空入力）でスキップすると manifest.yaml は変更されない."""
        manifest = _make_legacy_manifest(tmp_path)
        original = manifest.read_text(encoding="utf-8")

        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_playbooks.return_value = _MOCK_PLAYBOOKS
            result = runner.invoke(
                app,
                [
                    "search",
                    "playbook",
                    "apache",
                    "--movement",
                    "os_setup",
                    "--manifest",
                    str(manifest),
                ],
                input="\n",
            )

        assert result.exit_code == 0
        assert manifest.read_text(encoding="utf-8") == original

    def test_out_of_range_number_is_warned(self, tmp_path: Path) -> None:
        """範囲外の番号は警告され、有効な番号のみ追記される."""
        manifest = _make_legacy_manifest(tmp_path)

        with (
            patch.dict("os.environ", _ENV_PATCH),
            patch("exastro_cdk.cli.search.fetch_access_token", return_value="token"),
            patch("exastro_cdk.cli.search.ITAClient") as mock_ita,
        ):
            mock_ita.return_value.search_playbooks.return_value = _MOCK_PLAYBOOKS
            result = runner.invoke(
                app,
                [
                    "search",
                    "playbook",
                    "apache",
                    "--movement",
                    "os_setup",
                    "--manifest",
                    str(manifest),
                ],
                input="1,99\n",
            )

        assert result.exit_code == 0
        assert "範囲外" in result.output
        written = yaml.safe_load(manifest.read_text(encoding="utf-8"))
        movement = next(m for m in written["movements"] if m["name"] == "os_setup")
        assert len(movement["playbooks"]) == 1
        assert movement["playbooks"][0]["item_name"] == "apache-install.yml"


class TestSearchHelp:
    """--help の表示テスト."""

    def test_search_help_shows_subcommands(self) -> None:
        """exastro-cdk search --help にサブコマンド一覧が表示される."""
        result = runner.invoke(app, ["search", "--help"])

        assert result.exit_code == 0
        assert "movement" in result.output
        assert "playbook" in result.output

    def test_movement_help_shows_orchestrator_option(self) -> None:
        """Search movement --help に --orchestrator オプションが表示される."""
        result = runner.invoke(app, ["search", "movement", "--help"])

        assert result.exit_code == 0
        assert "--orchestrator" in result.output
        assert "ansible_role" in result.output
