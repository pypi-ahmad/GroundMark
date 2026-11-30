"""Minimal stand-in for an openai.OpenAI client used by tests that exercise
src.llm's `_invoke_structured` without a real network call.
Mimics only the attributes `_invoke_structured` actually reads
(`responses.parse`, `_groundmark_model`) -- not the rest of OpenAI's surface.

Must not: grow real HTTP/network behavior; keep this a pure in-memory fake
whose response is fixed at construction time.

Next: src/llm.py's `_invoke_structured`, the function this fakes.
"""

from types import SimpleNamespace


def _fake_usage():
    return SimpleNamespace(
        input_tokens=100,
        output_tokens=20,
        input_tokens_details=SimpleNamespace(cached_tokens=30),
    )


class FakeLLM:
    def __init__(self, result):
        self._groundmark_model = "gpt-6.1-sol"

        def parse(**kwargs):
            schema = kwargs.get("text_format")
            parsed = result
            if schema is not None and result is not None and schema.__name__ == "LegacyParsePage":
                data = result.model_dump()
                data["blocks"] = [{k: v for k, v in b.items() if k != "structure"}
                                   for b in data["blocks"]]
                parsed = schema.model_validate(data)
            return SimpleNamespace(
                status="completed",
                model="test-model",
                usage=_fake_usage(),
                output_parsed=parsed,
            )

        self.responses = SimpleNamespace(parse=parse)
