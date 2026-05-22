# テスト

このディレクトリには `exastro-cdk` の自動テストが格納されています。

テストは外部依存の有無によって **`unit/`** と **`api/`** の 2 層に分離されています。

---

## ディレクトリ構成

```
tests/
├── .env                        # ITA 接続情報（git 管理外）
├── unit/                       # 単体テスト（外部 ITA 不要）
│   ├── test_cli.py
│   ├── test_engine.py
│   ├── test_movement_resource.py
│   └── test_conductor_resource.py
└── api/                        # API 統合テスト（実 ITA 環境必要）
    ├── conftest.py             # 共通フィクスチャ・CLI オプション定義
    ├── pytest.ini              # マーカー定義
    ├── conductor/              # Conductor API 学習テスト → README.md 参照
    └── movement/               # Movement API 学習テスト
        ├── ansible_role/       # Ansible Legacy Role → README.md 参照
        └── ansible_lebacy/     # Ansible Legacy
```

---

## 単体テスト（`tests/unit/`）

外部依存なし。`requests.Session` を `MagicMock` で差し替えて動作を検証します。

```bash
cd exastro-cdk
pytest tests/unit/ -v
```

| ファイル | 対象 |
|---|---|
| `test_cli.py` | `exastro-cdk init` コマンド |
| `test_engine.py` | `CDKEngine`（manifest ロード・ITA 登録フロー） |
| `test_movement_resource.py` | `MovementResource.create()` |
| `test_conductor_resource.py` | `ConductorResource.create()` |

---

## API 統合テスト（`tests/api/`）

実際の Exastro ITA 環境に接続して動作を検証する**学習テスト**です。

### 事前準備

`tests/.env` を作成し、接続情報を記載してください。

```env
EXASTRO_BASE_URL=http://<ホスト名>:<ポート>
EXASTRO_ORGANIZATION=<オーガニゼーション ID>
EXASTRO_WORKSPACE=<ワークスペース ID>
REFRESH_TOKEN=<リフレッシュトークン>
```

リフレッシュトークンは Exastro Platform 管理コンソールから取得してください。

### 実行方法

```bash
cd exastro-cdk

# 全 API テスト（手動専用テストを除く）
pytest tests/api/ -v

# サブディレクトリ別に実行
pytest tests/api/conductor/ -v -s
pytest tests/api/movement/ansible_role/ -v -s
```

詳細は各サブディレクトリの README を参照してください。

- [tests/api/conductor/README.md](api/conductor/README.md)
- [tests/api/movement/ansible_role/README.md](api/movement/ansible_role/README.md)

### 手動実行専用テスト（`@pytest.mark.manual`）

`@pytest.mark.manual` が付いたテストは通常実行では自動スキップされます。
廃止（discard）操作など、副作用があるテストに使用しています。

| CLI オプション | 説明 |
|---|---|
| `--movement-id=<id>` | 廃止対象の movement_id を指定 |
| `--conductor-id=<id>` | 廃止対象の conductor_class_id を指定 |

```bash
# Movement 廃止テスト
pytest -m manual --movement-id=<uuid> tests/api/movement/ansible_role/

# Conductor 廃止テスト
pytest -m manual --conductor-id=<uuid> tests/api/conductor/
```

### クリーンアップ

API テストはテストセッション終了時に作成したリソースを自動で廃止します（`conftest.py` の autouse fixture）。
手動テスト以外で ITA 上にゴミが残ることはありません。

---

## テスト設計方針

- **`unit/`** はモックのみ使用。ITA 環境なしで `pytest tests/unit/` が常に通ること。
- **`api/`** は ITA API の実際の挙動を学習・記録する目的で作成（CI 対象外）。
- 副作用を伴う操作（廃止・削除）は `@pytest.mark.manual` で通常実行から分離。
- テストの作成・確認の流れは `TestXxxColumnInfo` → `TestXxxCreate` → `TestXxxFilter` → `TestXxxDiscard` の順が基本。
