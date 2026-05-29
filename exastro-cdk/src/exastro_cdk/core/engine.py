# exastro-cdk/src/exastro_cdk/core/engine.py
import os
from dataclasses import asdict
from pathlib import Path

import yaml  # type: ignore[import-untyped]
from jinja2 import Environment, FileSystemLoader
from rich import print as rprint

from exastro_cdk.core.config import ExastroConfig, load_config
from exastro_cdk.models.manifest import (
    ConductorModel,
    ManifestModel,
    MovementModel,
    PlaybookBindingModel,
    RoleBindingModel,
)
from exastro_cdk.services.ita_client import ITAClient
from exastro_cdk.services.token import fetch_access_token


def _strip_none(obj: object) -> object:
    """dict/list を再帰的に走査して None 値および空リストのキーを除去する."""
    if isinstance(obj, dict):
        return {k: _strip_none(v) for k, v in obj.items() if v is not None and v != []}
    if isinstance(obj, list):
        return [_strip_none(item) for item in obj]
    return obj


class CDKEngine:
    """Exastro CDKコアエンジン.

    このクラスはCLIコマンドから呼び出され、プロジェクトの初期化やビルド処理を担当します.
    """

    def __init__(self, project_path: Path):
        """CDKEngineの初期化."""
        self.project_path = project_path
        # 各種テンプレートが格納されているディレクトリを指定
        template_dir = Path(__file__).parent.parent / "templates"
        self.env = Environment(loader=FileSystemLoader(template_dir))

    def run_sync_process(
        self,
        manifest_path: Path | None = None,
        dry_run: bool = False,
        yes: bool = False,
    ) -> None:
        """manifest.yaml の内容を Exastro ITA に同期します.

        Args:
            manifest_path: 対象マニフェストのパス。None の場合は project_path/manifest.yaml を使用。
            dry_run: True の場合、差分を表示するのみで変更を適用しない。
            yes: True の場合、確認プロンプトをスキップして自動適用する。
        """
        import typer

        manifest_file = (
            manifest_path if manifest_path else (self.project_path / "manifest.yaml")
        )

        if not manifest_file.exists():
            raise FileNotFoundError(f"manifest.yaml が見つかりません: {manifest_file}")

        manifest_data = self._load_and_validate(manifest_file)

        to_create_movements = [m for m in manifest_data.movements if not m.movement_id]
        to_skip_movements = [m for m in manifest_data.movements if m.movement_id]
        create_conductor = not manifest_data.conductor.conductor_id

        rprint("\n[bold]Changes to apply:[/bold]")
        for m in to_create_movements:
            rprint(f"  [green]+[/green] Movement: {m.name} [dim](CREATE)[/dim]")
        for m in to_skip_movements:
            rprint(f"  [dim]=[/dim] Movement: {m.name} [dim](SKIP)[/dim]")
        if create_conductor:
            rprint(
                f"  [green]+[/green] Conductor: {manifest_data.conductor.name} [dim](CREATE)[/dim]"
            )
        else:
            rprint(
                f"  [dim]=[/dim] Conductor: {manifest_data.conductor.name} [dim](SKIP)[/dim]"
            )

        n_changes = len(to_create_movements) + (1 if create_conductor else 0)

        if n_changes == 0:
            rprint("\n[dim]No changes to apply.[/dim]")
            return

        if dry_run:
            rprint(f"\n[dim]Dry run: {n_changes} change(s) would be applied.[/dim]")
            return

        if not yes:
            if not typer.confirm(f"\nApply {n_changes} change(s)?", default=False):
                rprint("[dim]Aborted.[/dim]")
                return

        config = load_config()
        self._sync_initial_ita_structure(manifest_data, config)

    def run_init_process(self, manifest_path: Path | None = None) -> None:
        """プロジェクトの初期化プロセスを実行します."""
        target_manifest = self.project_path / "manifest.yaml"

        # 1. manifest.yaml の準備
        if manifest_path and manifest_path.exists():
            # 外部マニフェストが指定された場合はコピー（または読み込み）
            import shutil

            shutil.copy(manifest_path, target_manifest)
        elif not target_manifest.exists():
            # 存在しない場合はテンプレートから作成
            # TODO: 将来的には対話型(Interactive)で workspace_id 等を受け取る
            self._create_manifest(
                workspace_id=os.getenv("EXASTRO_WORKSPACE", "new-workspace"),
                conductor_name="Default Conductor",
            )

            return  # ここで終了。次のステップはユーザーが manifest.yaml を編集してから実行する想定

        # 2. ロードとバリデーション
        manifest_data = self._load_and_validate(target_manifest)

        # 3. ローカルディレクトリ(Ansible Roles)の作成
        self._scaffold_local_files(manifest_data)

        # 4. ITAへの初期登録
        config = load_config()
        self._sync_initial_ita_structure(manifest_data, config)

    def _create_manifest(self, workspace_id: str, conductor_name: str) -> None:
        """テンプレートからマニフェストファイルを生成します.

        Args:
            workspace_id: ワークスペースID
            conductor_name: Conductorの名前
        """
        template = self.env.get_template("manifest.yaml.j2")

        # テンプレートに渡す変数
        context = {
            "workspace_id": workspace_id,
            "conductor_name": conductor_name,
            "conductor_description": f"{conductor_name} の自動構築フロー",
            "movements": [
                {"name": "os_setup", "description": "OS基本設定"},
                {"name": "apache_install", "description": "Apacheインストール"},
            ],
        }

        rendered_content = template.render(context)

        # ローカルに保存
        manifest_path = self.project_path / "manifest.yaml"
        manifest_path.write_text(rendered_content, encoding="utf-8")

    @staticmethod
    def _deserialize_movement(m: dict) -> MovementModel:
        """YAML dict から MovementModel を生成する. playbooks/roles はネスト構造を展開する."""
        playbooks = [PlaybookBindingModel(**p) for p in m.get("playbooks", [])]
        roles = [RoleBindingModel(**r) for r in m.get("roles", [])]
        base = {k: v for k, v in m.items() if k not in ("playbooks", "roles")}
        return MovementModel(**base, playbooks=playbooks, roles=roles)

    def _load_and_validate(self, path: Path) -> ManifestModel:
        """マニフェストファイルを読み込み、バリデーションを行います."""
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f)

        # 現状の dataclass モデルを使用してマッピング
        # 本格的なバリデーションには Pydantic への移行を推奨
        movements = [self._deserialize_movement(m) for m in data.get("movements", [])]
        conductor_data = data.get("conductor", {})
        conductor = (
            ConductorModel(**conductor_data)
            if conductor_data
            else ConductorModel(name="Default Conductor")
        )
        return ManifestModel(
            workspace_id=data.get("workspace_id"),
            conductor=conductor,
            movements=movements,
        )

    def _sync_initial_ita_structure(
        self, manifest: ManifestModel, config: ExastroConfig
    ) -> None:
        """ManifestのMovement定義をITAに一括登録する.

        Args:
            manifest: バリデーション済みの ManifestModel
            config: 環境変数から読み込んだ ExastroConfig

        Raises:
            ConfigurationError: 必須環境変数が未設定の場合
            requests.HTTPError: ITA APIがエラーを返した場合
        """
        access_token = fetch_access_token(
            config.base_url, config.organization, config.refresh_token
        )

        # manifest.workspace_id が設定されていればITAターゲットとして優先
        workspace = manifest.workspace_id or config.workspace

        client = ITAClient(
            base_url=config.base_url,
            organization_id=config.organization,
            workspace_id=workspace,
            access_token=access_token,
        )

        registered: list[tuple[str, str]] = []
        failed: list[tuple[str, str]] = []

        for movement in manifest.movements:
            if movement.movement_id:
                rprint(
                    f"[dim][skip][/dim] {movement.name} は登録済みです (movement_id: {movement.movement_id})"
                )
                continue
            try:
                movement_id = client.create_movement(movement)
                movement.movement_id = movement_id
                registered.append((movement.name, movement_id))
            except Exception as e:
                rprint(
                    f"[yellow][warn][/yellow] {movement.name} の登録に失敗しました: {e}"
                )
                failed.append((movement.name, str(e)))

        rprint(
            f"[green]登録完了:[/green] {len(registered)} 件のMovementをITAに登録しました。"
        )
        for name, mid in registered:
            rprint(f"  - {name} (movement_id: {mid})")

        if failed:
            rprint(
                f"[red]登録失敗:[/red] {len(failed)} 件のMovementが登録できませんでした。"
            )
            for name, err in failed:
                rprint(f"  - {name}: {err}")
        else:
            if manifest.conductor.conductor_id:
                rprint(
                    f"[dim][skip][/dim] {manifest.conductor.name} は登録済みです (conductor_id: {manifest.conductor.conductor_id})"
                )
            else:
                conductor_id = client.create_conductor(
                    manifest.conductor, manifest.movements
                )
                manifest.conductor.conductor_id = conductor_id
                rprint(
                    f"[green]Conductor 登録完了:[/green] {manifest.conductor.name} (conductor_id: {conductor_id})"
                )

        self._write_manifest(manifest)

    def _write_manifest(self, manifest: ManifestModel) -> None:
        """ManifestModel の現在の状態を manifest.yaml に書き戻す."""
        data = _strip_none(asdict(manifest))
        path = self.project_path / "manifest.yaml"
        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(
                data, f, allow_unicode=True, default_flow_style=False, sort_keys=False
            )

    def _scaffold_local_files(self, manifest: ManifestModel) -> None:
        """マニフェストに基づいてローカルのディレクトリ構造を生成します."""
        for movement in manifest.movements:
            role_path = self.project_path / "ansible" / "roles" / movement.name
            (role_path / "tasks").mkdir(parents=True, exist_ok=True)
            (role_path / "defaults").mkdir(parents=True, exist_ok=True)
            (role_path / "tasks" / "main.yml").touch()
            (role_path / "defaults" / "main.yml").touch()
