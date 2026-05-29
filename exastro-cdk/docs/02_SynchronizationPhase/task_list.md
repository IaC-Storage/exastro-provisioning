# SYNCHRONIZATION_PHASE タスクリスト

## 現状サマリー

| コンポーネント | 状態 | 備考 |
|---|---|---|
| `cli/apply.py` | ✅ 実装・テスト済み | PR #56 |
| `engine.run_sync_process()` | ✅ 実装・テスト済み | PR #56 |
| 冪等性対応（スキップ判定） | ✅ 実装・テスト済み | PR #56 |
| `exastro-cdk search movement` | ✅ 実装・テスト済み | PR #47 |
| `exastro-cdk search playbook` | 未実装 | |
| `exastro-cdk search role` | 未実装（将来対応） | |

**Prerequisite:** 01_FoundationPhase の全タスク完了（Movement / Conductor 登録まで動作確認済み）

---

## タスクリスト

### 1. `exastro-cdk sync` でConductor作成ができる（01_FoundationPhase 引き継ぎ）✅ PR #56

- [x] 1-a. `cli/apply.py` に `sync` コマンドを実装
- [x] 1-b. `engine.py` に `run_sync_process()` を実装（Movement → Conductor の順で ITA 登録）
- [x] 1-c. 冪等性の初期対応（既存リソースのスキップ or 上書き判定）

### 2. 差分検出と Update 対応

- [ ] 2-a. ITA API から現在のリソース状態（current state）を取得する処理を実装
- [ ] 2-b. `manifest.yaml` の desired state と current state を比較する差分算出ロジックを実装
- [ ] 2-c. 差分がある場合のみ Update API を呼び出す処理を実装
- [ ] 2-d. 差分がない場合はスキップ（No-op）を実装

### 3. ロールパッケージ連携

- [ ] 3-a. ロールパッケージ（Ansible Role ZIP）のアップロード API ラッパーを実装
- [ ] 3-b. Movement-ロール紐付け API ラッパーを実装（交差テーブル操作）
- [ ] 3-c. Movement ID とロールパッケージ ID が確定してから紐付けを実行する依存制御を実装

### 4. 実行サマリ出力 ✅ PR #56

- [x] 4-a. `sync` 実行後に作成・更新・スキップの件数を標準出力に表示

### 5. `exastro-cdk search` コマンド

詳細仕様: [docs/specs/search-command.md](../specs/search-command.md)

#### 5-1. `search movement`（✅ 実装・テスト済み / PR #47）

- [x] 5-1-a. `MovementListResource` の実装（ITA Movement 一覧取得 API ラッパー）
- [x] 5-1-b. `ITAClient.search_movements()` の実装
- [x] 5-1-c. `exastro-cdk search movement` コマンドの実装
- [x] 5-1-d. キーワード検索（`movement_name` 部分一致）の実装
- [x] 5-1-e. `--orchestrator` / `--limit` / `--no-interactive` / `--manifest` / `--env-file` オプションの実装
- [x] 5-1-f. `manifest.yaml` への重複チェック付き追記の実装

#### 5-2. `search playbook`（❌ 未実装 / Issue #53）

- [ ] 5-2-a. ITA Playbook 素材一覧 API ラッパーを実装（取得元: ITA API または playbook-collection-docs index、要調査）
- [ ] 5-2-b. `ITAClient.search_playbooks()` を実装
- [ ] 5-2-c. `exastro-cdk search playbook` コマンドを実装（`--movement` オプション必須）
- [ ] 5-2-d. `--movement` 指定の Movement が `ansible_legacy` 以外の場合のバリデーション・エラー表示を実装
- [ ] 5-2-e. 選択した Playbook を `manifest.yaml` の対象 Movement の `playbooks:` へ追記（`include_order` の自動採番付き）

#### 5-3. `search role`（❌ 未実装・将来対応 / Issue #54）

- [ ] 5-3-a. ITA Role 一覧 API ラッパーを実装
- [ ] 5-3-b. `exastro-cdk search role` コマンドを実装（`--movement` オプション必須、対象は `ansible_role` Movement のみ）
- [ ] 5-3-c. 選択した Role を `manifest.yaml` の対象 Movement の `roles:` へ追記

---

## 依存関係

```
1-b engine.run_sync_process()  ←  01_FoundationPhase 完了
    ↓
1-a cli/apply.py sync コマンド
    ↓
1-c 冪等性初期対応（スキップ判定）
    ↓
2-a current state 取得
    ↓
2-b 差分算出
    ↓
2-c/2-d Update / No-op 制御

3-a ロールパッケージアップロード  ←  1-b と並行
3-b Movement-ロール紐付け        ←  1-b(Movement ID確定) + 3-a(ロールID確定) の両方が前提
    ↓
（Conductor 作成は 1-b に統合済み）

5-1 search movement  ←  ✅ 完了（PR #47）
5-2 search playbook  ←  5-1 完了後（manifest.yaml に Movement が存在する前提）
5-3 search role      ←  5-1 完了後（将来対応）
```

---

## 完了条件 (Exit Criteria)

1. `exastro-cdk sync` を実行すると、`manifest.yaml` の内容が Exastro ITA に反映される。
2. 差分がない場合はスキップされ、不要な API コールが発生しない。
3. 2 回連続で `sync` を実行しても結果が変わらない（冪等性の確認）。
4. 実行後のサマリ（作成・更新・スキップの件数）が標準出力に表示される。
