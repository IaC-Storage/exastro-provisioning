import json
from pathlib import Path
from typing import Annotated

import requests
import typer
import yaml  # type: ignore[import-untyped]
from dotenv import load_dotenv
from rich import print as rprint

from exastro_cdk.core.config import load_config
from exastro_cdk.services.ita_client import ITAClient
from exastro_cdk.services.token import fetch_access_token

search_app = typer.Typer(
    help="ITA上のリソースをキーワードで検索し、manifest.yamlに追記します",
    no_args_is_help=True,
)

_ORCHESTRATOR_CHOICES = [
    "ansible_role",
    "ansible_legacy",
    "ansible_pioneer",
    "terraform_cloud_ep",
]


def _resolve_orchestrator(orchestrator: str | None) -> str:
    """Orchestrator が None の場合は対話で選択させる. 無効な値はエラー終了する."""
    if orchestrator is not None:
        if orchestrator not in _ORCHESTRATOR_CHOICES:
            rprint(f"[red]無効なオーケストレータ種別:[/red] {orchestrator}")
            rprint(f"有効な値: {', '.join(_ORCHESTRATOR_CHOICES)}")
            raise typer.Exit(code=1)
        return orchestrator

    rprint("\nオーケストレータ種別を選択してください:")
    for i, o in enumerate(_ORCHESTRATOR_CHOICES, 1):
        rprint(f"  [{i}] {o}")
    raw = typer.prompt("選択番号")
    try:
        idx = int(raw)
        return _ORCHESTRATOR_CHOICES[idx - 1]
    except (ValueError, IndexError):
        rprint("[red]無効な選択です。[/red]")
        raise typer.Exit(code=1) from None


def _append_movements_to_manifest(
    manifest_path: Path,
    selected: list[dict],
    orchestrator: str,
) -> list[dict]:
    """manifest.yaml の movements セクションに選択した Movement を追記する.

    Args:
        manifest_path: manifest.yaml のパス.
        selected: 追記する Movement の parameter 辞書リスト.
        orchestrator: オーケストレータ種別（追記エントリに付与される）.

    Returns:
        実際に追記したエントリ（name, movement_id を含む辞書）のリスト（重複スキップ分は含まない）.
    """
    with open(manifest_path, encoding="utf-8") as f:
        data: dict = yaml.safe_load(f) or {}

    existing_movements: list = data.get("movements") or []
    existing_names: set[str] = {m["name"] for m in existing_movements if "name" in m}
    if not existing_movements:
        data["movements"] = []

    appended: list[dict] = []
    for item in selected:
        name = item.get("movement_name", "")
        if not name:
            continue
        if name in existing_names:
            rprint(f"[yellow][skip][/yellow] {name} は既に manifest.yaml に存在します")
            continue
        movement_id: str | None = item.get("movement_id") or None
        entry: dict = {"name": name, "orchestrator": orchestrator}
        if movement_id:
            entry["movement_id"] = movement_id
        data["movements"].append(entry)
        existing_names.add(name)
        appended.append({"name": name, "movement_id": movement_id})

    with open(manifest_path, "w", encoding="utf-8") as f:
        yaml.dump(
            data, f, allow_unicode=True, default_flow_style=False, sort_keys=False
        )

    return appended


def _build_ita_client(
    keyword: str, orchestrator: str, limit: int
) -> tuple[ITAClient, list[dict]]:
    """ITAClient を生成して Movement を検索する.

    Args:
        keyword: 検索キーワード.
        orchestrator: オーケストレータ種別.
        limit: 取得件数上限.

    Returns:
        (client, results) のタプル.
    """
    config = load_config()
    access_token = fetch_access_token(
        config.base_url, config.organization, config.refresh_token
    )
    client = ITAClient(
        base_url=config.base_url,
        organization_id=config.organization,
        workspace_id=config.workspace,
        access_token=access_token,
    )
    results = client.search_movements(keyword, orchestrator=orchestrator, limit=limit)
    return client, results


def _parse_selection(raw: str, results: list[dict]) -> list[dict]:
    """カンマ区切りの番号入力を Movement リストに変換する.

    Args:
        raw: ユーザーが入力したカンマ区切り番号文字列.
        results: 検索結果リスト.

    Returns:
        選択された Movement の parameter 辞書リスト.
    """
    selected: list[dict] = []
    for token in raw.split(","):
        token = token.strip()
        if not token:
            continue
        try:
            idx = int(token)
        except ValueError:
            rprint(
                f"[yellow]警告:[/yellow] '{token}' は有効な番号ではありません。スキップします。"
            )
            continue
        if idx < 1 or idx > len(results):
            rprint(f"[yellow]警告:[/yellow] {idx} は範囲外です。スキップします。")
            continue
        selected.append(results[idx - 1])
    return selected


def _interactive_append(manifest: Path, results: list[dict], orchestrator: str) -> None:
    """対話形式で Movement を選択し manifest.yaml へ追記する.

    Args:
        manifest: 追記先 manifest.yaml のパス.
        results: 検索結果リスト.
        orchestrator: 選択した Movement に付与するオーケストレータ種別.
    """
    if not manifest.exists():
        rprint(
            f"[yellow]警告:[/yellow] {manifest} が見つかりません。manifest.yaml を先に作成してください。"
        )
        raise typer.Exit(code=1)

    raw = typer.prompt(
        "\nmanifest.yaml に追記する Movement を選択してください (番号をカンマ区切りで入力, Enter でスキップ)",
        default="",
    )
    if not raw.strip():
        rprint("[dim]スキップしました。[/dim]")
        return

    selected = _parse_selection(raw, results)
    if not selected:
        rprint("[dim]有効な選択がありませんでした。[/dim]")
        return

    try:
        appended = _append_movements_to_manifest(manifest, selected, orchestrator)
    except Exception as e:
        rprint(f"[bold red]manifest.yaml の更新に失敗しました:[/bold red] {e}")
        raise typer.Exit(code=1) from e

    if appended:
        rprint("\n[green]追記しました:[/green]")
        rprint("  movements:")
        for entry in appended:
            rprint(f"    - name: {entry['name']}")
            rprint(f"      orchestrator: {orchestrator}")
            if entry.get("movement_id"):
                rprint(f"      movement_id: {entry['movement_id']}")


@search_app.command("movement")
def movement_command(
    keyword: Annotated[
        str, typer.Argument(help="検索キーワード（Movement 名に部分一致）")
    ] = "",
    orchestrator: Annotated[
        str | None,
        typer.Option(
            "--orchestrator",
            "-o",
            help=(
                "オーケストレータ種別 "
                "(ansible_role / ansible_legacy / ansible_pioneer / terraform_cloud_ep)。"
                "省略時は対話で選択"
            ),
        ),
    ] = None,
    limit: Annotated[
        int,
        typer.Option("--limit", "-l", help="表示件数の上限"),
    ] = 20,
    no_interactive: Annotated[
        bool,
        typer.Option(
            "--no-interactive", help="対話なしで検索結果一覧のみ出力（CI 向け）"
        ),
    ] = False,
    manifest: Annotated[
        Path,
        typer.Option("--manifest", "-m", help="追記先 manifest.yaml のパス"),
    ] = Path("manifest.yaml"),
    env_file: Annotated[
        Path | None,
        typer.Option(
            "--env-file",
            "-e",
            help="接続情報を記載した .env ファイルのパス",
            exists=True,
            dir_okay=False,
        ),
    ] = None,
) -> None:
    """ITA上のMovementをキーワードで検索し、manifest.yamlに追記します."""
    if env_file:
        load_dotenv(env_file, override=True)
        rprint(f"[dim]Loaded env file:[/dim] {env_file}")

    resolved_orchestrator = _resolve_orchestrator(orchestrator)

    try:
        _client, results = _build_ita_client(keyword, resolved_orchestrator, limit)
    except requests.HTTPError as e:
        rprint(f"[bold red]HTTP Error:[/bold red] {e}")
        if e.response is not None:
            try:
                body = json.loads(e.response.text)
                rprint(
                    f"[dim]Response body:[/dim] {json.dumps(body, ensure_ascii=False, indent=2)}"
                )
            except ValueError:
                rprint(f"[dim]Response body:[/dim] {e.response.text}")
        raise typer.Exit(code=1) from e
    except Exception as e:
        rprint(f"[bold red]Error:[/bold red] {e}")
        raise typer.Exit(code=1) from e

    if not results:
        rprint("[dim]検索結果が0件でした。[/dim]")
        return

    rprint(f"\n[bold]検索結果 ({len(results)}件):[/bold]")
    for i, item in enumerate(results, start=1):
        name = item.get("movement_name", "（名前なし）")
        desc = item.get("remarks") or ""
        desc_part = f" - {desc}" if desc else ""
        rprint(f"  [{i}] {name}{desc_part}")

    if not no_interactive:
        _interactive_append(manifest, results, resolved_orchestrator)


@search_app.command("playbook")
def playbook_command(
    keyword: Annotated[
        str, typer.Argument(help="検索キーワード（Playbook 素材名に部分一致）")
    ] = "",
    movement: Annotated[
        str | None,
        typer.Option(
            "--movement",
            help="紐付け先の Movement 名（manifest.yaml 内の ansible_legacy Movement）。省略時は対話で選択",
        ),
    ] = None,
    limit: Annotated[
        int,
        typer.Option("--limit", "-l", help="表示件数の上限"),
    ] = 20,
    no_interactive: Annotated[
        bool,
        typer.Option(
            "--no-interactive", help="対話なしで検索結果一覧のみ出力（CI 向け）"
        ),
    ] = False,
    manifest: Annotated[
        Path,
        typer.Option("--manifest", "-m", help="追記先 manifest.yaml のパス"),
    ] = Path("manifest.yaml"),
    env_file: Annotated[
        Path | None,
        typer.Option(
            "--env-file",
            "-e",
            help="接続情報を記載した .env ファイルのパス",
            exists=True,
            dir_okay=False,
        ),
    ] = None,
) -> None:
    """Playbook素材をキーワードで検索し、ansible_legacy MovementのPlaybook紐付けに追記します（未実装）."""
    rprint("[yellow]exastro-cdk search playbook は未実装です。[/yellow]")
    raise typer.Exit(code=1)
