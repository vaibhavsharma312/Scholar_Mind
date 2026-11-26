"""Print the Gemini models THIS key is allowed to call."""
import google.generativeai as genai

from mcp_server.config import settings

genai.configure(api_key=settings.gemini_api_key)
for m in genai.list_models():
    if "generateContent" in m.supported_generation_methods:
        print(m.name)
        