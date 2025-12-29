from dataclasses import dataclass
from typing import Callable, Dict, Any

@dataclass
class MethodSpec:
    name: str
    modality: str
    version: str
    forward_factory: Callable[[], Any]
    inversion_factory: Callable[[], Any]

REGISTRY: Dict[str, MethodSpec] = {}

def register(spec: MethodSpec) -> None:
    REGISTRY[spec.name] = spec
