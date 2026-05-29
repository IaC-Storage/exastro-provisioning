# exastro-cdk/src/exastro_cdk/cli/test.py
from pathlib import Path
from typing import Annotated

import typer
from rich import print as rprint


def test(
    scenario: Annotated[
        str | None,
        typer.Option("--scenario", help="実行するシナリオ名"),
    ] = None,
    manifest: Annotated[
        Path,
        typer.Option("--manifest", "-m", help="対象 manifest.yaml のパス"),
    ] = Path("manifest.yaml"),
    env_file: Annotated[
        Path | None,
        typer.Option(
            "--env-file",
            "-e",
            help=".env ファイルのパス",
            exists=True,
            dir_okay=False,
        ),
    ] = None,
    no_cleanup: Annotated[
        bool,
        typer.Option("--no-cleanup", help="テスト後にパラメータ設定を削除しない"),
    ] = False,
) -> None:
    """manifest.yaml に定義されたテストシナリオを実行します."""
    rprint(
        "[yellow]exastro-cdk test は未実装です（ValidationAndTestPhase で実装予定）。[/yellow]"
    )
    raise typer.Exit(code=1)
