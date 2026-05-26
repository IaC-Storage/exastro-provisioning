from dataclasses import dataclass, field


@dataclass
class MovementModel:
    """Movementの定義モデル."""

    name: str
    description: str = ""
    orchestrator: str = "ansible_role"
    host_specific_format: str = "IP"  # "IP" or "ホスト名" (TODO)
    movement_id: str | None = None
    playbooks: list[str] = field(default_factory=list)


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
