## IDE連携 (JSON Schema)

`manifest.yaml` を編集する際、VSCode 等の IDE で**入力補完・バリデーション**を有効にできます。

### 前提

VSCode の場合は [YAML 拡張 (Red Hat)](https://marketplace.visualstudio.com/items?itemName=redhat.vscode-yaml) をインストールしてください。
プロジェクトの `exastro-cdk/.vscode/settings.json` に設定済みのため、拡張を入れるだけで自動的にスキーマが適用されます。

### 入力補完

`orchestrator:` など enum フィールドでは候補が表示されます。

```yaml
movements:
  - name: "os_setup"
    orchestrator:  # ← Ctrl+Space で候補表示
    # 候補: ansible_role / ansible_legacy / ansible_pioneer / terraform_cloud_ep
```

### バリデーション（リアルタイム検出）

不正なキーや必須フィールドの漏れをエディタ上で即時検出できます。

```yaml
conductor:
  namee: "typo"  # ← 赤波線: Property namee is not allowed.

movements:
  - description: "name を書き忘れた"  # ← 赤波線: Property name is required.
```

### スキーマファイル

スキーマの定義は `exastro-cdk/schemas/manifest.schema.json` で管理しています。
`ManifestModel` / `ConductorModel` / `MovementModel`（`src/exastro_cdk/models/manifest.py`）の変更に合わせて更新してください。
