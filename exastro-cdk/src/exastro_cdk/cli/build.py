# exastro-cdk/src/exastro_cdk/cli/build.py
from pathlib import Path
from typing import Annotated

import typer
from rich import print as rprint

schema_app = typer.Typer()


def build(
    output: Annotated[
        Path,
        typer.Option("--output", "-o", help="出力先ディレクトリ"),
    ] = Path("dist"),
    version: Annotated[
        str | None,
        typer.Option("--version", help="kym バージョンを明示指定"),
    ] = None,
    manifest: Annotated[
        Path,
        typer.Option("--manifest", "-m", help="対象 manifest.yaml のパス"),
    ] = Path("manifest.yaml"),
    skip_verify: Annotated[
        bool,
        typer.Option("--skip-verify", help="ビルド前バリデーションをスキップ"),
    ] = False,
) -> None:
    """カートリッジを kym ファイルとしてパッケージングします."""
    rprint(
        "[yellow]exastro-cdk build は未実装です（PackagingAndReleasePhase で実装予定）。[/yellow]"
    )
    raise typer.Exit(code=1)
