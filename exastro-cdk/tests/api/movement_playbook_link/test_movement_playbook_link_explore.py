"""Movement-Playbook 紐付けメニュー名 探索テスト.

=================================

目的:
  ITA の Movement-Playbook 紐付けメニュー（Ansible Legacy 向け）の
  正式なメニュー名を確認し、POST 時に使用するフィールド名を特定する。

  このテストは Issue #28 のブロッカー解消を目的とした「学習用テスト」であり、
  実際のリソース実装（Issue #31, #32）の前提条件を確認するために使用する。

対象 API:
  GET /api/{org}/workspaces/{ws}/ita/menu/{candidate}/info/column/
      → 候補メニュー名が有効かどうかを確認し、フィールド名一覧を取得する

候補メニュー名（いずれが正解か不明のため全て試す）:
  movement_details_ansible_legacy
  movement_playbook_link
  pattern_link_ansible_legacy
  movement_ansible_legacy_pattern_link

テストの流れ:
  1. 候補メニュー名を全て試し、200 を返すものを特定する
  2. 有効なメニューのカラム一覧を表示する
  3. movement_id / playbook_file_id に相当するフィールド名を確認する

"""

import pytest

CANDIDATE_MENUS = [
    "movement_details_ansible_legacy",
    "movement_playbook_link",
    "pattern_link_ansible_legacy",
    "movement_ansible_legacy_pattern_link",
]


def _find_valid_menus(api_client, ita_url) -> list[tuple[str, dict]]:
    """候補メニュー名を全て試し、有効な (menu_name, columns) のリストを返す."""
    valid = []
    for candidate in CANDIDATE_MENUS:
        url = ita_url("menu", candidate, "info", "column")
        resp = api_client.get(url)
        if resp.status_code == 200 and resp.json().get("result") == "000-00000":
            columns = resp.json().get("data", {})
            valid.append((candidate, columns))
    return valid


class TestMovementPlaybookLinkMenuDiscovery:
    """Step1: Movement-Playbook 紐付けメニューの正式名称を探索する.

    候補メニュー名を全て試し、ITA が受け付けるメニュー名を特定する。
    """

    def test_find_valid_menu_name(self, api_client, ita_url):
        """候補メニュー名のうち少なくとも 1 つが 200 を返すこと."""
        results: dict[str, int] = {}
        for candidate in CANDIDATE_MENUS:
            url = ita_url("menu", candidate, "info", "column")
            resp = api_client.get(url)
            results[candidate] = resp.status_code
            print(f"\n  [{resp.status_code}] {candidate}")

        valid_names = [name for name, status in results.items() if status == 200]
        assert len(valid_names) >= 1, (
            "候補メニュー名のどれも 200 を返しませんでした。\n"
            "正式なメニュー名を別途確認し CANDIDATE_MENUS リストを更新してください。\n"
            "各候補のステータス:\n"
            + "\n".join(f"  {name}: {status}" for name, status in results.items())
        )
        print(f"\n有効なメニュー名: {valid_names}")

    def test_print_columns_of_valid_menu(self, api_client, ita_url):
        """【学習用】有効なメニューのカラム一覧を表示する.

        pytest -s で実行すると標準出力に出る。
        """
        valid = _find_valid_menus(api_client, ita_url)
        if not valid:
            pytest.skip(
                "有効なメニューが見つかりませんでした。"
                "test_find_valid_menu_name を先に確認してください。"
            )
        for menu_name, columns in valid:
            print(f"\n=== [{menu_name}] のカラム一覧 ({len(columns)} 件) ===")
            for key, label in columns.items():
                print(f"  - {key}: {label}")

    def test_valid_menu_has_movement_related_column(self, api_client, ita_url):
        """有効なメニューのカラムに movement 関連のフィールドが含まれること."""
        valid = _find_valid_menus(api_client, ita_url)
        if not valid:
            pytest.skip("有効なメニューが見つかりませんでした。")
        menu_name, columns = valid[0]
        movement_cols = [k for k in columns if "movement" in k.lower()]
        assert len(movement_cols) >= 1, (
            f"メニュー '{menu_name}' に 'movement' を含むカラムが見つかりません。\n"
            f"全カラム: {list(columns.keys())}"
        )
        print(f"\nmovement 関連カラム in '{menu_name}': {movement_cols}")

    def test_valid_menu_has_playbook_related_column(self, api_client, ita_url):
        """有効なメニューのカラムに playbook 関連のフィールドが含まれること."""
        valid = _find_valid_menus(api_client, ita_url)
        if not valid:
            pytest.skip("有効なメニューが見つかりませんでした。")
        menu_name, columns = valid[0]
        playbook_cols = [k for k in columns if "playbook" in k.lower()]
        assert len(playbook_cols) >= 1, (
            f"メニュー '{menu_name}' に 'playbook' を含むカラムが見つかりません。\n"
            f"全カラム: {list(columns.keys())}"
        )
        print(f"\nplaybook 関連カラム in '{menu_name}': {playbook_cols}")

    def test_print_link_field_candidates(self, api_client, ita_url):
        """【学習用】POST 時に使う可能性があるフィールド名候補を表示する.

        Issue #31 / #32 の実装で movement_id と playbook_file_id に
        相当するフィールド名を特定するためのテスト。
        pytest -s で実行すると標準出力に出る。
        """
        valid = _find_valid_menus(api_client, ita_url)
        if not valid:
            pytest.skip("有効なメニューが見つかりませんでした。")
        menu_name, columns = valid[0]
        candidates = {
            k: v
            for k, v in columns.items()
            if "movement" in k.lower() or "playbook" in k.lower()
        }
        print(f"\n=== [{menu_name}] POST フィールド候補 ===")
        for key, label in candidates.items():
            print(f"  - {key}: {label}")
