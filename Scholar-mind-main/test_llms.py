"""Check both providers load and respond, plus the failover wrapper."""
from agents.llm import _gemini, _groq, get_llm, GEMINI_FAST, GROQ_FAST

try:
    print("Gemini:", _gemini(GEMINI_FAST, 0.0).invoke("Reply exactly: gemini ok").content)
except Exception as exc:
    print("Gemini FAILED:", exc)

try:
    print("Groq:  ", _groq(GROQ_FAST, 0.0).invoke("Reply exactly: groq ok").content)
except Exception as exc:
    print("Groq FAILED:", exc)

try:
    print("Failover:", get_llm("fast").invoke("Reply exactly: failover ok").content)
except Exception as exc:
    print("Failover FAILED:", exc)
