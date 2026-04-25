import random
from dataclasses import dataclass, field


@dataclass
class RandomConfig:
    enabled: bool = False
    mode: str = "range"  # "range" | "set"
    min_val: int | float = 0.0
    max_val: int | float = 1.0
    values: list = field(default_factory=list)

    def resolve(self, rng: random.Random) -> int | float:
        if self.mode == "set":
            return rng.choice(self.values)
        # Range mode: use int arithmetic for int bounds, float otherwise.
        # This preserves the type contract set by the Step (pitch/velocity → int, pan → float).
        if isinstance(self.min_val, int) and isinstance(self.max_val, int):
            return rng.randint(self.min_val, self.max_val)
        return rng.uniform(float(self.min_val), float(self.max_val))
