import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Config:
    # Models
    triage_model: str = "claude-haiku-4-5-20251001"
    vision_model: str = "claude-sonnet-4-6"
    enable_extended_thinking: bool = True
    extended_thinking_budget_tokens: int = 4000

    # Prompt versioning — bump when you edit any prompt to invalidate cache
    prompt_version: str = "v3"

    # Concurrency
    max_concurrency: int = 8
    request_timeout_s: int = 90
    max_retries: int = 4

    # Image processing
    max_image_long_edge: int = 1568
    thumb_long_edge: int = 512
    blur_threshold: float = 60.0
    low_light_low: float = 40.0
    low_light_high: float = 220.0
    moire_threshold: float = 0.35
    saturation_std_threshold: float = 0.18
    ela_threshold: float = 12.0

    # Cache
    cache_dir: Path = field(default_factory=lambda: Path("./.cache"))
    cache_size_limit_gb: int = 4
    lru_max_items: int = 1024

    # Common screen aspect ratios for recapture detection
    common_screen_aspects: tuple = (
        (16, 9), (16, 10), (4, 3), (3, 2),
        (19.5, 9), (20, 9), (21, 9), (3, 4),
        (9, 16), (9, 19.5), (9, 20),
    )

    api_key_env: str = "ANTHROPIC_API_KEY"

    # Anthropic pricing constants (sourced 2026-06-19 from docs.anthropic.com/en/docs/about-claude/models)
    # claude-haiku-4-5: $0.80/MTok input, $4.00/MTok output
    # claude-sonnet-4-6: $3.00/MTok input, $15.00/MTok output
    haiku_cost_per_mtok_in: float = 0.80
    haiku_cost_per_mtok_out: float = 4.00
    sonnet_cost_per_mtok_in: float = 3.00
    sonnet_cost_per_mtok_out: float = 15.00

    def anthropic_api_key(self) -> str:
        key = os.environ.get(self.api_key_env)
        if not key:
            raise RuntimeError(f"Missing {self.api_key_env} environment variable")
        return key


CFG = Config()
