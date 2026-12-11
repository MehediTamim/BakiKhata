"""Fixed Ollama settings for every call, warm-up included.
Runner options must not change between calls or the model reloads."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class OllamaOptions:
    base_url: str = "http://127.0.0.1:11434"
    model: str = "qwen3:4b-instruct"
    timeout_s: float = 8.0  # equals Settings.llm_timeout_s
    num_predict: int = 256  # equals BudgetLimits.max_tokens_per_call
    warm_up_timeout_s: float = 60.0
    num_ctx: int = 4096
    num_thread: int = 6
    seed: int = 1

    def model_options(self) -> dict[str, float | int]:
        return {
            "temperature": 0.0,
            "repeat_penalty": 1.0,
            "num_ctx": self.num_ctx,
            "num_thread": self.num_thread,
            "num_predict": self.num_predict,
            "seed": self.seed,
        }
