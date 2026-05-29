# exastro-cdk/src/exastro_cdk/main.py
# CLIエントリーポイント (Typer/Click)

import logging

import typer

from exastro_cdk.cli import apply, build, init, search, verify
from exastro_cdk.cli import test as test_cmd

# メインのTyperアプリ作成
app = typer.Typer(
    help="Exastro CDK: Exastro ITA の構成管理をコードで自動化するツール",
    add_completion=False,
)

# 各サブコマンドモジュールを登録
app.command(name="init", help="プロジェクトを初期化し、ITA へ基本構成を登録します")(
    init.project
)
app.command(
    name="sync",
    help="manifest.yaml の内容を Exastro ITA に同期（デプロイ）します",
)(apply.sync)
app.command(
    name="verify",
    help="[DRAFT] manifest.yaml のスキーマ・整合性を検証します",
)(verify.verify)
app.command(
    name="test",
    help="[DRAFT] manifest.yaml に定義されたテストシナリオを実行します",
)(test_cmd.test)
app.command(
    name="build",
    help="[DRAFT] カートリッジを kym ファイルとしてパッケージングします",
)(build.build)
app.add_typer(
    build.schema_app,
    name="build-schema",
    help="Role からパラメータシートの定義を自動抽出します",
)
app.add_typer(
    search.search_app,
    name="search",
    help="ITA 上のリソースをキーワードで検索し、manifest.yaml に追記します",
)


def _configure_debug_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    pkg_logger = logging.getLogger("exastro_cdk")
    pkg_logger.setLevel(logging.DEBUG)
    if not pkg_logger.handlers:
        pkg_logger.addHandler(handler)


# バージョン表示用のコールバック
def version_callback(value: bool) -> None:
    """バージョン情報を表示するコールバック."""
    if value:
        # 実際にはパッケージのバージョンを取得するロジックに置き換え
        typer.echo("Exastro CDK version: 0.2.0 (SyncPhase)")
        raise typer.Exit()


@app.callback()
def main(
    version: bool | None = typer.Option(
        None,
        "--version",
        "-v",
        callback=version_callback,
        is_eager=True,
        help="バージョン情報を表示",
    ),
    debug: bool = typer.Option(
        False,
        "--debug",
        help="HTTPリクエスト/レスポンスの詳細をデバッグ出力する",
    ),
) -> None:
    """Exastro CDK - Single Source of Truth for Exastro IT Automation."""
    if debug:
        _configure_debug_logging()


if __name__ == "__main__":
    app()
