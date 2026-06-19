from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Claim:
    user_id: str
    image_paths: str
    user_claim: str
    claim_object: str
    claim_id: Optional[str] = None
    metadata: dict = field(default_factory=dict)

    @property
    def image_path_list(self) -> List[str]:
        return [p.strip() for p in self.image_paths.split(";") if p.strip()]
