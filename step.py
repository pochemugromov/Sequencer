import random
from dataclasses import dataclass, field

from random_config import RandomConfig

_PITCH_RANGE: dict = {"min_val": 0, "max_val": 127}
_VELOCITY_RANGE: dict = {"min_val": 0, "max_val": 127}
_PAN_RANGE: dict = {"min_val": -1.0, "max_val": 1.0}
_DELAY_MIX_RANGE: dict = {"min_val": 0.0, "max_val": 1.0}

_RANDOMIZABLE_PARAMS: frozenset[str] = frozenset({"pitch", "velocity", "pan", "delay_mix"})


@dataclass
class Step:
    enabled: bool = False
    pitch: int = 60
    velocity: int = 100
    pan: float = 0.0
    delay_mix: float = 0.0
    pitch_rand: RandomConfig = field(default_factory=lambda: RandomConfig(**_PITCH_RANGE))
    velocity_rand: RandomConfig = field(default_factory=lambda: RandomConfig(**_VELOCITY_RANGE))
    pan_rand: RandomConfig = field(default_factory=lambda: RandomConfig(**_PAN_RANGE))
    delay_mix_rand: RandomConfig = field(default_factory=lambda: RandomConfig(**_DELAY_MIX_RANGE))

    def rand_config_for(self, param: str) -> RandomConfig:
        if param not in _RANDOMIZABLE_PARAMS:
            raise ValueError(f"Unknown randomizable param: {param!r}. Must be one of {sorted(_RANDOMIZABLE_PARAMS)}")
        return {
            "pitch": self.pitch_rand,
            "velocity": self.velocity_rand,
            "pan": self.pan_rand,
            "delay_mix": self.delay_mix_rand,
        }[param]

    def resolved_pitch(self, rng: random.Random) -> int:
        if self.pitch_rand.enabled:
            return self.pitch_rand.resolve(rng)
        return self.pitch

    def resolved_velocity(self, rng: random.Random) -> int:
        if self.velocity_rand.enabled:
            return self.velocity_rand.resolve(rng)
        return self.velocity

    def resolved_pan(self, rng: random.Random) -> float:
        if self.pan_rand.enabled:
            return self.pan_rand.resolve(rng)
        return self.pan

    def resolved_delay_mix(self, rng: random.Random) -> float:
        if self.delay_mix_rand.enabled:
            return self.delay_mix_rand.resolve(rng)
        return self.delay_mix
