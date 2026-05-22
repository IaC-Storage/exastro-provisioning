# exastro-cdk/src/exastro_cdk/services/resources/conductor.py
# ITA上の Conductor リソースに対するCRUD操作を担当する

import json
import logging

import requests

from exastro_cdk.models.manifest import ConductorModel, MovementModel

logger = logging.getLogger(__name__)

# orchestra_id "3" は Ansible Legacy Role で確認済み。他は ITA のマスタ値に準拠。
_ORCHESTRA_ID: dict[str, str] = {
    "ansible_legacy": "1",
    "ansible_pioneer": "2",
    "ansible_role": "3",
    "terraform_cloud_ep": "4",
}

_CONDUCTOR_EDIT_PATH = "/menu/conductor_class_edit/conductor/class/maintenance/"
_X_START = 7475
_X_OFFSET = 300


class ConductorResource:
    """ITA Conductor リソースの操作クラス."""

    def __init__(self, session: requests.Session, ita_base_url: str) -> None:
        """ConductorResource の初期化.

        Args:
            session: 認証済み requests.Session
            ita_base_url: ITA ベース URL (例: https://.../api/{org_id}/workspaces/{ws_id}/ita)
        """
        self._session = session
        self._url = f"{ita_base_url}{_CONDUCTOR_EDIT_PATH}"

    def create(self, conductor: ConductorModel, movements: list[MovementModel]) -> str:
        """Conductor を ITA に登録し、払い出された conductor_class_id を返す.

        Args:
            conductor: 登録する Conductor の情報
            movements: Conductor に組み込む Movement のリスト（movement_id が設定済みであること）

        Returns:
            ITA が払い出した conductor_class_id（UUID文字列）

        Raises:
            KeyError: movement.orchestrator が未知のオーケストレータ種別の場合
            requests.HTTPError: APIがエラーレスポンスを返した場合
        """
        payload = self._build_payload(conductor, movements)

        logger.debug("POST %s", self._url)
        logger.debug("Request body: %s", json.dumps(payload, ensure_ascii=False))
        response = self._session.post(self._url, json=payload)
        logger.debug("Response status: %s", response.status_code)
        try:
            logger.debug(
                "Response body: %s",
                json.dumps(response.json(), ensure_ascii=False, indent=2),
            )
        except ValueError:
            logger.debug("Response body: %s", response.text)
        response.raise_for_status()
        return response.json()["data"]["conductor_class_id"]

    def _build_payload(
        self, conductor: ConductorModel, movements: list[MovementModel]
    ) -> dict:
        n = len(movements)
        movement_node_ids = [f"node-{i + 3}" for i in range(n)]

        payload: dict = {
            "config": {
                "nodeNumber": n + 2,
                "terminalNumber": 2 + n * 2,
                "edgeNumber": n + 1,
                "editorVersion": "2.0.0",
            },
            "conductor": {
                "id": None,
                "conductor_name": conductor.name,
                "last_update_date_time": None,
                "note": conductor.description,
                "notice_info": {},
                "grid_snap": True,
                "movement_width": "auto",
                "movement_white_space": "wrap",
            },
        }

        # start ノード (node-1)
        payload["node-1"] = {
            "type": "start",
            "id": "node-1",
            "terminal": {
                "terminal-1": {
                    "id": "terminal-1",
                    "type": "out",
                    "x": _X_START + 182,
                    "y": 8000,
                    "targetNode": movement_node_ids[0],
                    "edge": "line-1",
                }
            },
            "x": _X_START,
            "y": 7971,
            "w": 199.047,
            "h": 58,
        }

        # end ノード (node-2)
        end_x = _X_START + (n + 1) * _X_OFFSET
        payload["node-2"] = {
            "type": "end",
            "id": "node-2",
            "terminal": {
                "terminal-2": {
                    "id": "terminal-2",
                    "type": "in",
                    "x": end_x + 18,
                    "y": 8000,
                    "targetNode": movement_node_ids[-1],
                    "edge": f"line-{n + 1}",
                }
            },
            "end_type": "6",
            "x": end_x,
            "y": 7971,
            "w": 199.047,
            "h": 58,
        }

        # movement ノードと line を生成
        for i, movement in enumerate(movements):
            node_id = movement_node_ids[i]
            in_terminal_id = f"terminal-{2 * i + 5}"
            out_terminal_id = f"terminal-{2 * i + 6}"
            prev_node = "node-1" if i == 0 else movement_node_ids[i - 1]
            next_node = "node-2" if i == n - 1 else movement_node_ids[i + 1]
            in_line = f"line-{i + 1}"
            out_line = f"line-{i + 2}"
            x = _X_START + (i + 1) * _X_OFFSET

            payload[node_id] = {
                "type": "movement",
                "id": node_id,
                "terminal": {
                    in_terminal_id: {
                        "id": in_terminal_id,
                        "type": "in",
                        "x": x + 17,
                        "y": 8000,
                        "targetNode": prev_node,
                        "edge": in_line,
                    },
                    out_terminal_id: {
                        "id": out_terminal_id,
                        "type": "out",
                        "x": x + 247,
                        "y": 8000,
                        "targetNode": next_node,
                        "edge": out_line,
                    },
                },
                "movement_id": movement.movement_id,
                "skip_flag": 0,
                "operation_id": None,
                "orchestra_id": _ORCHESTRA_ID[movement.orchestrator],
                "movement_name": movement.name,
                "x": x,
                "y": 7971,
                "w": 264.297,
                "h": 58,
            }

            if i == 0:
                payload["line-1"] = {
                    "type": "edge",
                    "id": "line-1",
                    "outNode": "node-1",
                    "outTerminal": "terminal-1",
                    "inNode": node_id,
                    "inTerminal": in_terminal_id,
                }
            else:
                prev_out_terminal = f"terminal-{2 * (i - 1) + 6}"
                payload[in_line] = {
                    "type": "edge",
                    "id": in_line,
                    "outNode": prev_node,
                    "outTerminal": prev_out_terminal,
                    "inNode": node_id,
                    "inTerminal": in_terminal_id,
                }

        # 最後の movement → end の edge
        last_out_terminal = f"terminal-{2 * (n - 1) + 6}"
        payload[f"line-{n + 1}"] = {
            "type": "edge",
            "id": f"line-{n + 1}",
            "outNode": movement_node_ids[-1],
            "outTerminal": last_out_terminal,
            "inNode": "node-2",
            "inTerminal": "terminal-2",
        }

        return payload
