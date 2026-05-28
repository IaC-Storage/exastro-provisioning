# tests/unit/test_playbook_files_resource.py
import logging
from unittest.mock import MagicMock

import pytest
import requests

from exastro_cdk.services.resources.playbook_files import PlaybookFilesResource

_BASE_URL = "http://localhost:30080/api/test-org/workspaces/test-ws/ita"


def _make_mock_session() -> MagicMock:
    session = MagicMock(spec=requests.Session)
    session.post.return_value.raise_for_status = MagicMock()
    session.post.return_value.json.return_value = {
        "result": "000-00000",
        "data": [
            {"parameter": {"playbook_name": "test_playbook", "remarks": ""}},
        ],
    }
    return session


def _make_resource(mock_session: MagicMock) -> PlaybookFilesResource:
    return PlaybookFilesResource(session=mock_session, ita_base_url=_BASE_URL)


class TestPlaybookFilesResourceSearch:
    """PlaybookFilesResource.search() の単体テスト."""

    def test_posts_to_correct_url(self) -> None:
        """正しいメニュー URL（playbook_files/filter/）に POST する."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)

        resource.search("my_keyword")

        url = mock_session.post.call_args.args[0]
        assert url.startswith(_BASE_URL)
        assert "playbook_files/filter/" in url

    def test_query_param_file_no_is_set(self) -> None:
        """?file=no クエリパラメータが URL に付くこと."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)

        resource.search("my_keyword")

        url = mock_session.post.call_args.args[0]
        assert "?file=no" in url

    def test_returns_parameter_list(self) -> None:
        """レスポンスの data[*].parameter を抽出して返す."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)

        result = resource.search("test")

        assert result == [{"playbook_name": "test_playbook", "remarks": ""}]

    def test_excludes_discarded_records(self) -> None:
        """discard=1 のレコードは結果に含まれない."""
        mock_session = _make_mock_session()
        mock_session.post.return_value.json.return_value = {
            "result": "000-00000",
            "data": [
                {"parameter": {"playbook_name": "active_playbook", "discard": "0"}},
                {"parameter": {"playbook_name": "discarded_playbook", "discard": "1"}},
            ],
        }
        resource = _make_resource(mock_session)

        result = resource.search("")

        names = [r["playbook_name"] for r in result]
        assert "active_playbook" in names
        assert "discarded_playbook" not in names

    def test_includes_records_without_discard_field(self) -> None:
        """Discard フィールドが存在しないレコードは除外しない."""
        mock_session = _make_mock_session()
        mock_session.post.return_value.json.return_value = {
            "result": "000-00000",
            "data": [
                {"parameter": {"playbook_name": "no_discard_field"}},
            ],
        }
        resource = _make_resource(mock_session)

        result = resource.search("")

        assert len(result) == 1
        assert result[0]["playbook_name"] == "no_discard_field"

    def test_returns_empty_list_when_data_is_null(self) -> None:
        """Data が null のとき空リストを返す."""
        mock_session = _make_mock_session()
        mock_session.post.return_value.json.return_value = {
            "result": "000-00000",
            "data": None,
        }
        resource = _make_resource(mock_session)

        result = resource.search("nonexistent")

        assert result == []

    def test_returns_empty_list_when_data_is_empty(self) -> None:
        """Data が空配列のとき空リストを返す."""
        mock_session = _make_mock_session()
        mock_session.post.return_value.json.return_value = {
            "result": "000-00000",
            "data": [],
        }
        resource = _make_resource(mock_session)

        result = resource.search("nonexistent")

        assert result == []

    def test_http_error_propagates(self) -> None:
        """ITA API がエラーを返した場合、HTTPError がそのまま伝播する."""
        mock_session = _make_mock_session()
        mock_session.post.return_value.raise_for_status.side_effect = (
            requests.HTTPError("500 Internal Server Error")
        )
        resource = _make_resource(mock_session)

        with pytest.raises(requests.HTTPError):
            resource.search("keyword")

    def test_raise_for_status_is_called(self) -> None:
        """POST 成功後に raise_for_status() が呼ばれる."""
        mock_session = _make_mock_session()
        resource = _make_resource(mock_session)

        resource.search("keyword")

        mock_session.post.return_value.raise_for_status.assert_called_once()


class TestPlaybookFilesResourceLogging:
    """PlaybookFilesResource.search() のログ出力テスト."""

    def test_search_logs_post_url(self, caplog: pytest.LogCaptureFixture) -> None:
        """search() が POST 先 URL を DEBUG ログに出力する."""
        with caplog.at_level(
            logging.DEBUG,
            logger="exastro_cdk.services.resources.playbook_files",
        ):
            _make_resource(_make_mock_session()).search("keyword")

        assert any("playbook_files/filter/" in r.message for r in caplog.records)

    def test_search_logs_response_body_before_raise(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        """HTTPError 時でも raise_for_status() 前に response body がログに残る."""
        mock_session = _make_mock_session()
        mock_session.post.return_value.json.return_value = {
            "message": "ITA error detail"
        }
        mock_session.post.return_value.raise_for_status.side_effect = (
            requests.HTTPError("499")
        )

        with caplog.at_level(
            logging.DEBUG,
            logger="exastro_cdk.services.resources.playbook_files",
        ):
            with pytest.raises(requests.HTTPError):
                _make_resource(mock_session).search("keyword")

        assert any("ITA error detail" in r.message for r in caplog.records)
