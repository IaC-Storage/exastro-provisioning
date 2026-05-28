# search コマンド仕様

## 実装状況

| コンポーネント | 状態 | PR |
| :--- | :--- | :--- |
| `MovementListResource` | ✅ 実装・テスト済み | #47 |
| `ITAClient.search_movements()` | ✅ 実装・テスト済み | #47 |
| `exastro-cdk search movement` コマンド | ✅ 実装・テスト済み | #47 |
| キーワード検索（movement_name 部分一致） | ✅ 実装済み | #47 |
| `--orchestrator` / `--limit` / `--no-interactive` / `--manifest` / `--env-file` | ✅ 実装済み | #47 |
| manifest.yaml への重複チェック付き追記 | ✅ 実装済み | #47 |
| `exastro-cdk search playbook` コマンド | ❌ 未実装 | — |
| `exastro-cdk search role` コマンド | ❌ 未実装（将来対応） | — |
| description / タグフィールドによる検索 | ❌ 未実装（ITA レスポンス仕様要確認） | — |
| ローカルキャッシュ | ❌ 未実装（毎回 API を叩く） | — |

---

## 1. Why：コマンドの目的と価値

ITA上のリソース（Movement・Playbook・Role）をキーワードで検索し、`manifest.yaml` へ追記する手間を最小化することが目的です。

* **Playbookの再利用促進**: 既存のリソースをキーワード・タグで素早く発見することで、ゼロから実装するコストを削減します。
* **manifest.yaml への直接統合**: 検索結果をそのまま `manifest.yaml` の対応セクションへ対話形式で追記できます。
* **スキルハードルの低下**: ITA Web UI を手動で調べなくても、CLIから一気通貫で探せます。

---

## 2. What：仕様の詳細

### A. コマンド体系

```
exastro-cdk search <subcommand> [キーワード] [オプション]
```

| サブコマンド | 検索対象 | 追記先 |
| :--- | :--- | :--- |
| `movement` | ITA上の Movement 一覧 | `manifest.yaml` の `movements:` |
| `playbook` | Exastro 標準 Playbook 素材 | `manifest.yaml` の `movements[].playbooks:` |
| `role` | ITA 登録済み Role（将来対応） | `manifest.yaml` の `movements[].roles:` |

---

### B. `search movement`

#### 対象

ITA ワークスペース内の Movement 一覧（メニュー種別でフィルタ可能）。

#### シンタックス

```bash
exastro-cdk search movement [キーワード] --orchestrator <種別> [追加オプション]
```

| オプション | 必須 | デフォルト | 説明 |
| :--- | :--- | :--- | :--- |
| `--orchestrator` | ✅ 必須 | （対話入力） | オーケストレータ種別。省略時は選択肢を提示 |
| `--limit` | — | `20` | 表示件数の上限 |
| `--no-interactive` | — | `false` | 対話なしで検索結果一覧のみ出力（CI向け） |
| `--manifest` | — | `manifest.yaml` | 追記先マニフェストのパス |
| `--env-file` | — | なし | 接続情報を `.env` ファイルから読み込む |

`--orchestrator` の選択肢: `ansible_role` / `ansible_legacy` / `ansible_pioneer` / `terraform_cloud_ep`

#### 対話フロー

```
$ exastro-cdk search movement nginx --orchestrator ansible_legacy

検索結果 (3件):
  [1] ansible_legacy_nginx_setup        - Nginxのインストール・設定
  [2] ansible_legacy_nginx_vhost        - Nginx バーチャルホスト設定
  [3] ansible_legacy_nginx_ssl          - Nginx SSL証明書設定

manifest.yaml に追記するMovementを選択してください (番号をカンマ区切りで入力, Enterでスキップ): 1,3

追記しました:
  movements:
    - name: ansible_legacy_nginx_setup
      orchestrator: ansible_legacy
    - name: ansible_legacy_nginx_ssl
      orchestrator: ansible_legacy
```

`--orchestrator` 省略時:

```
$ exastro-cdk search movement nginx

オーケストレータ種別を選択してください:
  [1] ansible_role
  [2] ansible_legacy
  [3] ansible_pioneer
  [4] terraform_cloud_ep
選択: 2
```

#### manifest.yaml への追記

```yaml
movements:
  - name: ansible_legacy_nginx_setup
    orchestrator: ansible_legacy   # 検索時の --orchestrator が自動付与される
    description: ""
```

> `orchestrator` は必須フィールドであり、`search movement` が自動付与します。

---

### C. `search playbook`

#### 前提条件

* 対象 Movement が `orchestrator: ansible_legacy` であること。他の orchestrator の Movement に対しては `search role` を使用する。
* `--movement` で紐付け先 Movement を指定する（省略時は manifest.yaml の内容から対話で選択）。

#### シンタックス

```bash
exastro-cdk search playbook [キーワード] --movement <Movement名> [追加オプション]
```

| オプション | 必須 | デフォルト | 説明 |
| :--- | :--- | :--- | :--- |
| `--movement` | ✅ 必須 | （対話入力） | 紐付け先の Movement 名。省略時は一覧から選択 |
| `--limit` | — | `20` | 表示件数の上限 |
| `--no-interactive` | — | `false` | 対話なしで検索結果一覧のみ出力（CI向け） |
| `--manifest` | — | `manifest.yaml` | 追記先マニフェストのパス |
| `--env-file` | — | なし | 接続情報を `.env` ファイルから読み込む |

#### バリデーション

`--movement` で指定した Movement が `ansible_legacy` 以外の場合はエラー:

```
エラー: "role_setup" は ansible_role Movement です。
Playbook を紐付けられるのは ansible_legacy Movement のみです。
代わりに `exastro-cdk search role --movement role_setup` を使用してください。
```

#### 対話フロー

```
$ exastro-cdk search playbook --movement os_setup nginx

検索結果 (2件):
  [1] item_no: 10  Playbook素材名: ansible_playbook_nginx_install.yml
  [2] item_no: 20  Playbook素材名: ansible_playbook_nginx_vhost.yml

紐付けるPlaybookを選択してください (番号をカンマ区切り): 1,2

追記しました:
  movements:
    - name: os_setup
      playbooks:
        - item_no: 10
          item_name: ansible_playbook_nginx_install.yml
          include_order: 1
          description: ""
        - item_no: 20
          item_name: ansible_playbook_nginx_vhost.yml
          include_order: 2
          description: ""
```

#### manifest.yaml への追記

```yaml
movements:
  - name: os_setup
    orchestrator: ansible_legacy
    description: OS基本設定
    playbooks:
      - item_no: 10
        item_name: ansible_playbook_nginx_install.yml  # 表示用・sync では不使用
        include_order: 1                               # 既存エントリに続けて auto-increment
        description: ""                                # ユーザーが後から記入
```

> `include_order` は既存の `playbooks:` エントリ末尾に自動採番します。ユーザーは後から手動で並べ替え可能です。

---

### D. `search role`（将来対応）

`orchestrator: ansible_role` の Movement に対して Role を紐付けます。`search playbook` と対称的な設計になります。

```bash
exastro-cdk search role [キーワード] --movement <Movement名> [追加オプション]
```

manifest.yaml への追記:

```yaml
movements:
  - name: apache_install
    orchestrator: ansible_role
    roles:
      - item_no: 5
        item_name: ansible_role_apache
        include_order: 1
        description: ""
```

---

## 3. How：実行フロー例

```bash
# Movement を検索して manifest.yaml に追加
$ exastro-cdk search movement nginx --orchestrator ansible_legacy

# 追加した Movement に Playbook を紐付ける
$ exastro-cdk search playbook --movement os_setup nginx

# ITA に反映
$ exastro-cdk sync

# 対話なし（一覧表示のみ / CI向け）
$ exastro-cdk search movement nginx --orchestrator ansible_role --no-interactive
```

### `search movement` 内部処理フロー

```
--orchestrator が指定されていない場合、対話で選択を促す
    ↓
ITA API: 指定 orchestrator のメニューから Movement 一覧を取得
    ↓
キーワードでフィルタリング（ローカル処理）
    ↓
番号付きで結果一覧を表示
    ↓
ユーザーが追記する Movement を選択（--no-interactive の場合はここで終了）
    ↓
orchestrator フィールドを付与して manifest.yaml の movements セクションへ追記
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
| 7 | `search playbook` の Playbook 素材取得元 | ITA API（Playbook素材一覧メニュー）を直接叩くか、playbook-collection-docs の index を参照するか | 🔲 未解決 |
