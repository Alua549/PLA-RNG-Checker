from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class GameProfile:
    name: str
    group_seed_signature: Optional[bytes] = None


PLA_PROFILES = {
    "pla": GameProfile(
        name="Pokémon Legends: Arceus",
        group_seed_signature=None,
    )
}
