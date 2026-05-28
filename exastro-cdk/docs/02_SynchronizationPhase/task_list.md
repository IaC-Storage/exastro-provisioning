# SYNCHRONIZATION_PHASE タスクリスト

## 現状サマリー

| コンポーネント | 状態 | 備考 |
|---|---|---|
| `cli/apply.py` | 空 | `app = typer.Typer()` のみ |
| `engine.run_sync_process()` | 未実装 | |
| 冪等性対応 | 未実装 | |

**Prerequisite:** 01_FoundationPhase の全タスク完了（Movement / Conductor 登録まで動作確認済み）

---

## タスクリスト

### 1. `exastro-cdk sync` でConductor作成ができる（01_FoundationPhase 引き継ぎ）

- [ ] 1-a. `cli/apply.py` に `sync` コマンドを実装
- [ ] 1-b. `engine.py` に `run_sync_process()` を実装（Movement → Conductor の順で ITA 登録）
- [ ] 1-c. 冪等性の初期対応（既存リソースのスキップ or 上書き判定）

### 2. 差分検出と Update 対応

- [ ] 2-a. ITA API から現在のリソース状態（current state）を取得する処理を実装
- [ ] 2-b. `manifest.yaml` の desired state と current state を比較する差分算出ロジックを実装
- [ ] 2-c. 差分がある場合のみ Update API を呼び出す処理を実装
- [ ] 2-d. 差分がない場合はスキップ（No-op）を実装

### 3. ロールパッケージ連携

- [ ] 3-a. ロールパッケージ（Ansible Role ZIP）のアップロード API ラッパーを実装
- [ ] 3-b. Movement-ロール紐付け API ラッパーを実装（交差テーブル操作）
- [ ] 3-c. Movement ID とロールパッケージ ID が確定してから紐付けを実行する依存制御を実装

### 4. 実行サマリ出力

- [ ] 4-a. `sync` 実行後に作成・更新・スキップの件数を標準出力に表示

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
```

---

## 完了条件 (Exit Criteria)

1. `exastro-cdk sync` を実行すると、`manifest.yaml` の内容が Exastro ITA に反映される。
2. 差分がない場合はスキップされ、不要な API コールが発生しない。
3. 2 回連続で `sync` を実行しても結果が変わらない（冪等性の確認）。
4. 実行後のサマリ（作成・更新・スキップの件数）が標準出力に表示される。
