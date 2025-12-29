from dataclasses import dataclass
from typing import Callable, Dict, Any

@dataclass
class Objective:
    misfit: Callable[[Dict[str, Any]], float]
    regularization: Callable[[Dict[str, Any]], float]
    beta: float = 1.0

    def __call__(self, model: Dict[str, Any]) -> float:
        return float(self.misfit(model) + self.beta * self.regularization(model))
