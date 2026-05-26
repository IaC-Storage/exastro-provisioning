"""Playbook素材集 取得API の学習用テスト.

=================================

対象 API:
  GET  /api/{org}/workspaces/{ws}/ita/menu/{menu}/info/column/
       → Playbook素材集 のフィールド名（REST キー名）一覧を取得する

{menu} に渡すメニュー名:
  playbook_files … Playbook素材集

テストの流れ:
  1. info/column/ でフィールド名を確認する
  2. Playbook素材集 の filter API で Playbook素材のレコード を取得する

"""

import pytest

PLAYBOOK_FILES_MENU = "playbook_files"


class TestPlaybookFilesColumnInfo:
    """Step1: info/column/ API の挙動を確認する.

    Playbook素材集 登録に必要なフィールド名（REST キー名）はここで調べる。
    """

    def test_get_column_list_status_200(self, api_client, ita_url):
        """カラム一覧取得が 200 を返すこと."""
        url = ita_url("menu", PLAYBOOK_FILES_MENU, "info", "column")
        resp = api_client.get(url)
        assert resp.status_code == 200, (
            f"Expected 200, got {resp.status_code}\n{resp.text}"
        )

    def test_get_column_list_result_ok(self, api_client, ita_url):
        """レスポンスの result が成功コード "000-00000" であること."""
        url = ita_url("menu", PLAYBOOK_FILES_MENU, "info", "column")
        resp = api_client.get(url)
        body = resp.json()
        assert body.get("result") == "000-00000", (
            f"Unexpected result: {body.get('result')}\nfull response: {body}"
        )

    def test_get_column_list_has_data(self, api_client, ita_url):
        """Data フィールドにカラム名の辞書が入っていること."""
        url = ita_url("menu", PLAYBOOK_FILES_MENU, "info", "column")
        resp = api_client.get(url)
        body = resp.json()
        columns = body.get("data")
        assert isinstance(columns, dict), f"data should be a dict, got: {type(columns)}"
        assert len(columns) > 0, "column dict is empty"

    def test_print_all_columns(self, api_client, ita_url):
        """【学習用】取得したカラム名を全件表示する.

        pytest -s で実行すると標準出力に出る。
        """
        url = ita_url("menu", PLAYBOOK_FILES_MENU, "info", "column")
        resp = api_client.get(url)
        columns = resp.json().get("data", {})
        print("Columns in Playbook素材集:")
        for key, label in columns.items():
            print(f"  {key}: {label}")


class TestPlaybookFilesRead:
    """Step2: Playbook素材集 の filter API を呼び出してみる.

    info/column/ で確認したフィールドを使って、filter API を呼び出す。
    """

    def test_filter_playbook_files_by_item_no(self, api_client, ita_url):
        """項番で filter API を呼び出してみる."""
        url = ita_url("menu", PLAYBOOK_FILES_MENU, "filter")
        # filter API は POST + JSON ボディ。各フィールドに演算子をネストして指定する。
        # NORMAL: 完全一致 / LIST: 複数値 OR / RANGE: 範囲検索
        # ?file=no を付けるとファイルバイナリをレスポンスに含まない（軽量化）
        filter_body = {
            "item_no": {"NORMAL": "10"},  # 項番 で絞り込む例
        }
        resp = api_client.post(url + "?file=no", json=filter_body)
        assert resp.status_code == 200, (
            f"Expected 200, got {resp.status_code}\n{resp.text}"
        )
        body = resp.json()
        assert body.get("result") == "000-00000", (
            f"Unexpected result: {body.get('result')}\nfull response: {body}"
        )
        records = body.get("data", [])
        print(f"Found {len(records)} records matching filter:")

        import json

        for record in records:
            print(json.dumps(record, ensure_ascii=False, indent=2))

    def test_filter_playbook_files_by_playbook_name(self, api_client, ita_url):
        """Playbook名で filter API を呼び出してみる."""
        url = ita_url("menu", PLAYBOOK_FILES_MENU, "filter")
        filter_body = {
            "playbook_name": {
                "NORMAL": "~[Exastro standard] API call/Basic authentication"
            },  # プレイブック名で絞り込む例
        }
        resp = api_client.post(url + "?file=no", json=filter_body)
        assert resp.status_code == 200, (
            f"Expected 200, got {resp.status_code}\n{resp.text}"
        )
        body = resp.json()
        assert body.get("result") == "000-00000", (
            f"Unexpected result: {body.get('result')}\nfull response: {body}"
        )
        records = body.get("data", [])
        print(f"Found {len(records)} records matching filter:")

        import json

        for record in records:
            print(json.dumps(record, ensure_ascii=False, indent=2))

    def test_partial_match_operator_returns_records(self, api_client, ita_url):
        """「~」プレフィックスで部分一致フィルタが機能し、結果が 1 件以上返ること.

        NORMAL オペレータに "~" を先頭に付けると部分一致になることを確認する。
        """
        url = ita_url("menu", PLAYBOOK_FILES_MENU, "filter")
        filter_body = {
            "playbook_name": {"NORMAL": "~[Exastro"},  # 部分一致: "[Exastro" を含む名前
        }
        resp = api_client.post(url + "?file=no", json=filter_body)
        assert resp.status_code == 200, (
            f"Expected 200, got {resp.status_code}\n{resp.text}"
        )
        body = resp.json()
        assert body.get("result") == "000-00000", (
            f"Unexpected result: {body.get('result')}\nfull response: {body}"
        )
        records = body.get("data") or []
        assert len(records) > 0, (
            "部分一致フィルタ (NORMAL: ~[Exastro) でレコードが 0 件でした。\n"
            "テスト環境に '[Exastro' を含む Playbook 素材が登録されているか確認してください。"
        )
        print(f"\n部分一致フィルタで {len(records)} 件ヒット")

    def test_partial_match_result_names_contain_keyword(self, api_client, ita_url):
        """部分一致フィルタの結果が、キーワードを名前に含むレコードだけであること.

        フィルタが正しく機能しており、無関係なレコードを返さないことを確認する。
        """
        keyword = "[Exastro"
        url = ita_url("menu", PLAYBOOK_FILES_MENU, "filter")
        filter_body = {"playbook_name": {"NORMAL": f"~{keyword}"}}
        resp = api_client.post(url + "?file=no", json=filter_body)
        assert resp.status_code == 200, (
            f"Expected 200, got {resp.status_code}\n{resp.text}"
        )
        records = resp.json().get("data") or []
        if not records:
            pytest.skip("部分一致フィルタの結果が 0 件のためスキップ")
        for record in records:
            name = record.get("parameter", {}).get("playbook_name", "")
            assert keyword in name, (
                f"フィルタ結果に '{keyword}' を含まないレコードが含まれています: {name}"
            )
        print(f"\n全 {len(records)} 件が '{keyword}' を含む名前でした ✓")
