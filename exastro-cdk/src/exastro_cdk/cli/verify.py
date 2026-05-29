# exastro-cdk/src/exastro_cdk/cli/verify.py
from pathlib import Path
from typing import Annotated

import typer
from rich import print as rprint


def verify(
    manifest: Annotated[
        Path,
        typer.Option("--manifest", "-m", help="検証対象 manifest.yaml のパス"),
    ] = Path("manifest.yaml"),
    strict: Annotated[
        bool,
        typer.Option("--strict", help="警告レベルの項目もエラーとして扱う"),
    ] = False,
) -> None:
    """manifest.yaml のスキーマ・参照整合性・命名規則を検証します."""
    rprint(
        "[yellow]exastro-cdk verify は未実装です（ValidationAndTestPhase で実装予定）。[/yellow]"
    )
    raise typer.Exit(code=1)
