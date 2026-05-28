# search コマンド仕様

## 実装状況

| コンポーネント | 状態 | PR |
| :--- | :--- | :--- |
| `MovementListResource` | ✅ 実装・テスト済み | #47 |
| `ITAClient.search_movements()` | ✅ 実装・テスト済み | #47 |
| `exastro-cdk search` コマンド | ✅ 実装・テスト済み | #47 |
| キーワード検索（movement_name 部分一致） | ✅ 実装済み | #47 |
| `--tag` / `--limit` / `--no-interactive` / `--manifest` / `--env-file` | ✅ 実装済み | #47 |
| manifest.yaml への重複チェック付き追記 | ✅ 実装済み | #47 |
| description / タグフィールドによる検索 | ❌ 未実装（ITA レスポンス仕様要確認） | — |
| ローカルキャッシュ | ❌ 未実装（毎回 API を叩く） | — |

---

## 1. Why：コマンドの目的と価値

標準Playbookライブラリ（playbook-collection-docs）に収録されたAnsible Roleを、ITA上のMovementとして検索・発見し、`manifest.yaml` へ追記する手間を最小化することが目的です。

* **Playbookの再利用促進**: 既存の標準Playbookをキーワード・タグで素早く発見することで、ゼロから実装するコストを削減します。
* **manifest.yaml への直接統合**: 検索結果をそのまま `manifest.yaml` の `movements` セクションへ対話形式で追記できます。
* **スキルハードルの低下**: ITA Web UIや playbook-collection-docs のリポジトリを手動で調べなくても、CLIから一気通貫で探せます。

---

## 2. What：仕様の詳細

### A. 前提条件

対象ワークスペースに [exastro-suite/playbook-collection-docs](https://github.com/exastro-suite/playbook-collection-docs/tree/master/ansible_role_templates) の Ansible Playbook（ansible_role_templates）があらかじめインポートされていること。

インポート済みのMovement一覧をITA APIで取得し、ローカルで検索・フィルタリングを行います。

> **決定（MVP）:** キャッシュなし。毎回 ITA API を叩く。Movement 数が多い場合のパフォーマンス改善はキャッシュ機能として将来対応（未決事項 #2 参照）。

### B. 検索対象フィールド

| フィールド | 説明 |
| :--- | :--- |
| **Movement名** | `ansible_role_OS-RH_setup_nginx` のようなID |
| **説明文** | Movement に付与された description |
| **タグ** | Movement に付与されたタグ（ITA上でどう管理されるか要確認） |

> **決定（MVP）:** `movement_name`（ITA filter API の部分一致）のみを検索対象とする。description・タグによるフィルタは ITA レスポンスのフィールド仕様確認後に対応（未決事項 #1 参照）。`--tag` オプションは movement_name の部分一致として実装済み。

### C. 対話フロー

```
$ exastro-cdk search nginx

検索結果 (3件):
  [1] ansible_role_OS-RH_setup_nginx       - Nginxのインストール・設定
  [2] ansible_role_OS-RH_setup_nginx_vhost - Nginx バーチャルホスト設定
  [3] ansible_role_OS-RH_setup_nginx_ssl   - Nginx SSL証明書設定

manifest.yaml に追記するMovementを選択してください (番号をカンマ区切りで入力, Enterでスキップ): 1,3

追記しました:
  movements:
    - name: ansible_role_OS-RH_setup_nginx
    - name: ansible_role_OS-RH_setup_nginx_ssl
```

### D. manifest.yaml への反映

選択したMovementを `manifest.yaml` の `movements` セクションへ追記します。既存の `movements` が存在する場合はリストに追加します。

```yaml
# 追記例
movements:
  - name: ansible_role_OS-RH_setup_nginx
  - name: ansible_role_OS-RH_setup_nginx_ssl
```

> **決定（MVP）:** 重複チェックあり。既存の `movements` に同名のエントリが存在する場合は追記せず警告を表示する。

### E. オプション

| オプション | デフォルト | 説明 |
| :--- | :--- | :--- |
| `--tag` | なし | タグでフィルタリング |
| `--limit` | `20` | 表示件数の上限 |
| `--no-interactive` | `false` | 対話なしで検索結果一覧のみ出力（CI向け） |
| `--manifest` | `manifest.yaml` | 追記先マニフェストのパス |
| `--env-file` | なし | 接続情報を `.env` ファイルから読み込む |

---

## 3. How：実行フロー

```bash
# キーワード検索
$ exastro-cdk search nginx

# タグ絞り込み
$ exastro-cdk search --tag os-setup

# 対話なし（一覧表示のみ）
$ exastro-cdk search nginx --no-interactive
```

### 内部処理フロー

```
ITA API: ワークスペース内のMovement一覧を取得
    ↓
キーワード・タグでフィルタリング（ローカル処理）
    ↓
番号付きで結果一覧を表示
    ↓
ユーザーが追記するMovementを選択（--no-interactive の場合はここで終了）
    ↓
manifest.yaml の movements セクションへ追記
    ↓
追記内容をサマリ表示
```

---

## 4. 未決事項

| # | 項目 | 選択肢・論点 | 状態 |
| :--- | :--- | :--- | :--- |
| 1 | 検索メタデータの取得元 | ITA APIのMovementレスポンスのみ vs playbook-collection-docs のREADME/YAMLヘッダをsidecarとして管理 | 🔲 未解決 |
| 2 | キャッシュ戦略 | Movement一覧をローカルにキャッシュして高速化するか、毎回APIを叩くか | ✅ MVP では毎回 API を叩く方針で決定 |
| 3 | タグの仕様 | ITAのMovementにタグフィールドが存在するか確認が必要 | 🔲 未解決（現状は movement_name の部分一致で代替） |
| 4 | 検索アルゴリズム | 前方一致・部分一致・あいまい検索のどれを採用するか | ✅ ITA filter API の部分一致（`~keyword`）を採用 |
| 5 | オフライン対応 | ITA接続なしでローカルのキャッシュだけで検索できるモードを持たせるか | ✅ MVP では対応しない方針で決定 |
| 6 | `init` との連携 | `search` → Movement選択 → `init` を一連のフローとして統合する `scaffold` コマンドを将来的に設けるか | 🔲 将来検討 |
