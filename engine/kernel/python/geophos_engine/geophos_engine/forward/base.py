from typing import Any, Dict, Protocol

class ForwardModel(Protocol):
    def predict(self, model: Dict[str, Any], survey: Dict[str, Any]) -> Dict[str, Any]: ...
