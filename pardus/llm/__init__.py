"""Optional LLM enhancement layer.

The deterministic core computes every number; the LLM layer only
improves prose and can generate code for novel tasks. With ``llm=None``
every hook is a no-op — the engine ships a full report offline.

Number-safety invariant: a polish hook may rephrase, but the set of
numbers in the text must survive unchanged. Each hook re-extracts
numbers after polishing and rejects the LLM output on mismatch.
"""

from __future__ import annotations

import re

_NUM_RE = re.compile(r"-?\d+(?:[.,]\d+)?%?")


def _numbers(text: str) -> list[str]:
    return sorted(_NUM_RE.findall(text or ""))


class LLMLayer:
    """Wraps an optional LangChain chat model. All hooks degrade to
    identity when no model is configured."""

    def __init__(self, llm=None):
        self.llm = llm

    @classmethod
    def from_model_id(cls, model_id: str | None):
        if not model_id:
            return cls(None)
        try:
            from langchain.chat_models import init_chat_model
            return cls(init_chat_model(model_id))
        except Exception:
            return cls(None)

    # ---------------------------------------------------------- prose hooks
    def _ask(self, prompt: str) -> str | None:
        if self.llm is None:
            return None
        try:
            resp = self.llm.invoke(prompt)
            return getattr(resp, "content", None) or str(resp)
        except Exception:
            return None

    def polish_narrative(self, narrative_md: str, lang: str) -> str:
        out = self._ask(
            f"Rewrite the following analysis paragraph for a senior decision-maker. "
            f"Keep ALL numbers exactly as they are. Keep markdown. Respond only with "
            f"the rewritten text, in language '{lang}'.\n\n{narrative_md}")
        if out and _numbers(out) == _numbers(narrative_md):
            return out.strip()
        return narrative_md

    def write_exec_summary(self, findings: list[str], lang: str) -> list[str] | None:
        out = self._ask(
            "Rewrite these key findings as punchy one-line statements for an "
            "executive summary. Keep every number unchanged. One finding per line, "
            f"same order, language '{lang}':\n\n" + "\n".join(findings))
        if not out:
            return None
        lines = [ln.strip("-• ").strip() for ln in out.splitlines() if ln.strip()]
        if len(lines) == len(findings) and _numbers("\n".join(lines)) == _numbers("\n".join(findings)):
            return lines
        return None

    # ---------------------------------------------------------- codegen worker
    def codegen_task(self, objective: str, profile_summary: str,
                     data: dict, max_retries: int = 3) -> dict | None:
        """Generate → sandbox-execute → fix loop for a novel task, mirroring
        the generate/execute/fix pattern of
        ai_data_science_team.templates.agent_templates. Returns the executed
        function's dict result, or None."""
        if self.llm is None:
            return None
        from ai_data_science_team.parsers.parsers import PythonOutputParser
        from ai_data_science_team.utils.regex import relocate_imports_inside_function
        from ai_data_science_team.utils.sandbox import run_code_sandboxed_subprocess

        parser = PythonOutputParser()
        prompt = (
            "Write a python function `pardus_task(data_raw)` that receives a dict "
            "of a pandas DataFrame (orient='split'), performs this analysis, and "
            "returns a JSON-serializable dict with keys headline, narrative_md, "
            "tables, data_for_d3. Use pandas/numpy/scipy/sklearn/statsmodels only. "
            f"All numbers must be computed from the data.\n\nObjective: {objective}\n\n"
            f"Data profile:\n{profile_summary}\n\nRespond with only the code.")
        error = None
        for _ in range(max_retries):
            ask = prompt if error is None else (
                prompt + f"\n\nYour previous code failed with:\n{error}\nFix it.")
            raw = self._ask(ask)
            if not raw:
                return None
            code = relocate_imports_inside_function(parser.parse(raw))
            try:
                result, err = run_code_sandboxed_subprocess(
                    code_snippet=code, function_name="pardus_task",
                    data=data, timeout=90, data_format="dataframe")
                if err:
                    error = str(err)[:800]
                    continue
                if isinstance(result, dict) and "headline" in result:
                    return result
                error = f"function returned {type(result)}; expected dict with 'headline'"
            except Exception as e:
                error = str(e)[:800]
        return None
