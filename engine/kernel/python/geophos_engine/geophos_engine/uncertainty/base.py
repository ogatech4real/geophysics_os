from dataclasses import dataclass
from typing import Any, Dict, Optional

@dataclass
class Uncertainty:
    method: str
    summary: Dict[str, Any]
    details_uri: Optional[str]=None
