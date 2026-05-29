# exastro-cdk/src/exastro_cdk/cli/apply.py
import json
from pathlib import Path
from typing import Annotated

import requests
import typer
from dotenv import load_dotenv
from rich import print as rprint

from exastro_cdk.core.engine import CDKEngine

app = typer.Typer()


@app.command()
def sync(
    manifest: Annotated[
        Path | None,
        typer.Option("--manifest", "-m", help="対象マニフェストのパス"),
    ] = None,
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
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="差分を表示するのみで実際の変更は行わない"),
    ] = False,
    yes: Annotated[
        bool,
        typer.Option("--yes", "-y", help="確認プロンプトをスキップして自動適用"),
    ] = False,
) -> None:
    """manifest.yaml の内容を Exastro ITA に同期します."""
    if env_file:
        load_dotenv(env_file, override=True)
        rprint(f"[dim]Loaded env file:[/dim] {env_file}")

    try:
        engine = CDKEngine(Path.cwd())
        engine.run_sync_process(manifest_path=manifest, dry_run=dry_run, yes=yes)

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
