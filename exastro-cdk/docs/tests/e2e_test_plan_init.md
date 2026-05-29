# E2E テスト実装プラン — `init` コマンド

## 1. 目標

`exastro-cdk init` の Stage 2（manifest.yaml 読み込み → ITA 登録 → manifest.yaml 書き戻し）を、
**実際のローカル ITA インスタンスに対して実行し、期待どおりの結果が得られること**を自動検証する。

CI/CD 連携は現時点では対象外。ローカル開発環境での手動実行を前提とする。

---

## 2. スコープ

| 対象 | 内容 |
|---|---|
| CLI エントリポイント | `exastro-cdk init <path> --env-file <path>` |
| Movement 登録 | ITA に Movement が作成され、`manifest.yaml` に `movement_id` が書き戻される |
| Conductor 登録 | ITA に Conductor が作成され、`manifest.yaml` に `conductor_id` が書き戻される |
| ローカル構造生成 | `ansible/roles/<name>/tasks/main.yml` が作成される |
| クリーンアップ | テスト後に ITA 上の Movement/Conductor が廃止される |

対象外（別フェーズ）:
- `apply` / `sync` コマンドの E2E テスト
- CI/CD パイプライン連携
- Playbook/Role のアップロード

---

## 3. ディレクトリ構造

```
tests/
├── .env                      # 接続情報（既存）
├── unit/                     # 外部依存なし（既存）
├── api/                      # ITA API の直接テスト（既存）
└── e2e/                      # ← 今回追加
    ├── __init__.py
    ├── conftest.py           # fixture: isolated_project_dir, api_client, cleanup
    └── init/
        ├── __init__.py
        └── test_init_e2e.py  # E2E テストケース
```

`tests/api/conftest.py` の認証 fixture（`api_client`, `ita_url`）は `tests/e2e/conftest.py` から流用する。

---

## 4. テストケース一覧

### 4.1 Movement 登録の検証

| テスト名 | 検証内容 |
|---|---|
| `test_init_creates_movement_in_ita` | ITA filter API で movement_name が見つかること |
| `test_init_movement_id_written_to_manifest` | `manifest.yaml` の `movement_id` が UUID 形式で書き込まれること |
| `test_init_second_run_skips_registered_movement` | 2 回目実行で `[skip]` ログが出て ITA に重複登録されないこと |

### 4.2 Conductor 登録の検証

| テスト名 | 検証内容 |
|---|---|
| `test_init_creates_conductor_in_ita` | ITA filter API で conductor_name が見つかること |
| `test_init_conductor_id_written_to_manifest` | `manifest.yaml` の `conductor_id` が書き込まれること |

### 4.3 ローカル構造の検証

| テスト名 | 検証内容 |
|---|---|
| `test_init_creates_ansible_role_directories` | `ansible/roles/<name>/tasks/main.yml` が生成されること |

### 4.4 Stage 1 → Stage 2 の連続実行

| テスト名 | 検証内容 |
|---|---|
| `test_init_stage1_then_stage2_full_flow` | manifest なし → Stage 1 生成 → manifest 編集 → Stage 2 実行の一連フロー |

---

## 5. テストデータ設計

### 最小 manifest（テスト用）

衝突回避のため Movement/Conductor 名に `pytest-e2e-` プレフィックスと短い UUID サフィックスを付ける。

```yaml
workspace_id: "manage-movement"       # tests/.env の EXASTRO_WORKSPACE に対応

conductor:
  name: "pytest-e2e-conductor-<uuid>"
  description: "E2E テスト用 Conductor"

movements:
  - name: "pytest-e2e-movement-<uuid>"
    orchestrator: "ansible_role"
    description: "E2E テスト用 Movement"
```

### fixture: `isolated_project_dir`

```python
@pytest.fixture
def isolated_project_dir(tmp_path, manifest_content):
    manifest = tmp_path / "manifest.yaml"
    manifest.write_text(manifest_content, encoding="utf-8")
    return tmp_path
```

`tmp_path` を使うことで各テストが独立した作業ディレクトリを持つ。

---

## 6. CLI 呼び出し方法

`typer.testing.CliRunner` を使用し、実 ITA への接続を伴う形で実行する。

```python
from typer.testing import CliRunner
from exastro_cdk.main import app

runner = CliRunner()

def test_init_creates_movement_in_ita(isolated_project_dir, api_client, ita_url):
    result = runner.invoke(app, [
        "init", str(isolated_project_dir),
        "--env-file", str(ENV_FILE),
    ])
    assert result.exit_code == 0

    # manifest.yaml を読んで movement_id を取得
    manifest = yaml.safe_load((isolated_project_dir / "manifest.yaml").read_text())
    movement_id = manifest["movements"][0].get("movement_id")
    assert movement_id  # 書き戻されていること

    # ITA API で実際に登録されているか確認
    resp = api_client.post(ita_url("menu", "movement_list_ansible_role", "filter") + "?file=no",
                           json={"movement_id": {"LIST": [movement_id]}})
    assert resp.json().get("result") == "000-00000"
    assert resp.json().get("data")   # 1 件以上ヒット
```

---

## 7. クリーンアップ戦略

`scope="module"` の autouse fixture で、テスト終了後に ITA 上のリソースを廃止する。

```
cleanup_e2e_resources (autouse, module scope)
  └── ITA filter で pytest-e2e- プレフィックスのリソースを一括取得
  └── maintenance/all/ で discard=1 に更新
```

`tests/api/conftest.py` の `cleanup_test_movements` と同じパターンを踏襲する。

---

## 8. 実行方法

```bash
# E2E テストのみ実行（実 ITA 接続が必要）
pytest tests/e2e/ -v

# 特定のテストクラスのみ
pytest tests/e2e/init/test_init_e2e.py::TestMovementRegistration -v -s
```

`tests/.env` に以下が設定されている必要がある:

| 変数名 | 説明 |
|---|---|
| `EXASTRO_BASE_URL` | ローカル ITA の URL |
| `EXASTRO_ORGANIZATION` | オーガナイゼーション ID |
| `EXASTRO_WORKSPACE` | ワークスペース ID |
| `REFRESH_TOKEN` | OpenID Connect リフレッシュトークン |

---

## 9. 実装ステップ（インクリメンタル）

### Step 1: scaffold（1 〜 2 時間）
- `tests/e2e/__init__.py`, `tests/e2e/init/__init__.py` を作成
- `tests/e2e/conftest.py` を作成（`api_client`, `ita_url`, `isolated_project_dir`, cleanup fixture）
- `tests/e2e/init/test_init_e2e.py` を空ファイルで作成し、`pytest tests/e2e/ -v` が通ることを確認

### Step 2: Movement 登録テスト（2 〜 3 時間）
- `test_init_creates_movement_in_ita` を実装・実行
- `test_init_movement_id_written_to_manifest` を実装・実行
- クリーンアップ fixture が正常動作することを確認

### Step 3: Conductor 登録テスト（1 〜 2 時間）
- `test_init_creates_conductor_in_ita` を実装・実行
- `test_init_conductor_id_written_to_manifest` を実装・実行

### Step 4: ローカル構造・2 回目実行テスト（1 時間）
- `test_init_creates_ansible_role_directories` を実装
- `test_init_second_run_skips_registered_movement` を実装

### Step 5: フルフロー統合テスト（1 〜 2 時間）
- `test_init_stage1_then_stage2_full_flow` を実装
- 全テストを通してパスすることを確認

---

## 10. 完了条件

1. `pytest tests/e2e/ -v` を実行すると全ケースが PASSED または SKIPPED になる
2. テスト実行後に ITA 上の `pytest-e2e-` リソースが廃止されている
3. テストが冪等（繰り返し実行しても結果が変わらない）
