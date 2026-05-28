from dataclasses import dataclass, field


@dataclass
class PlaybookBindingModel:
    """ansible_legacy Movement への Playbook 紐付け定義."""

    item_no: int
    item_name: str
    include_order: int
    description: str = ""


@dataclass
class RoleBindingModel:
    """ansible_role Movement への Role 紐付け定義."""

    item_no: int
    item_name: str
    include_order: int
    description: str = ""


@dataclass
class MovementModel:
    """Movementの定義モデル."""

    name: str
    orchestrator: str
    description: str = ""
    host_specific_format: str = "IP"  # "IP" or "ホスト名" (TODO)
    movement_id: str | None = None
    playbooks: list[PlaybookBindingModel] = field(default_factory=list)
    roles: list[RoleBindingModel] = field(default_factory=list)


@dataclass
class ConductorModel:
    """Conductorの定義モデル."""

    name: str
    description: str = ""
    conductor_id: str | None = None


@dataclass
class ManifestModel:
    """マニフェストの定義モデル."""

    workspace_id: str
    conductor: ConductorModel = field(
        default_factory=lambda: ConductorModel(name="Default Conductor")
    )
    movements: list[MovementModel] = field(default_factory=list)
