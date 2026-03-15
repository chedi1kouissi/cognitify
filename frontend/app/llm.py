"""
Local LLM Interface (Ollama)

Wraps a local Ollama instance for local inference instead of llama-cpp.
"""

import requests
import json

class LocalLLM:
    """Interface to a locally-hosted Ollama model."""

    def __init__(
        self,
        model_path: str = "gemma3:4b", # Using model_path argument as model name for backward compatibility
        n_ctx: int = 4096,
        n_gpu_layers: int = 0,
        verbose: bool = False,
    ):
        self.model = model_path
        self.api_url = "http://localhost:11434/api"

    def generate(
        self,
        prompt: str,
        max_tokens: int = 1024,
        temperature: float = 0.3,
        top_p: float = 0.9,
        stop: list[str] | None = None,
    ) -> str:
        """
        Generate a completion for the given prompt using Ollama.
        """
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "top_p": top_p,
                "num_predict": max_tokens,
                "stop": stop or []
            }
        }
        
        try:
            response = requests.post(f"{self.api_url}/generate", json=payload)
            response.raise_for_status()
            return response.json().get("response", "").strip()
        except Exception as e:
            return f"Error connecting to Ollama: {str(e)}"

    def chat(
        self,
        messages: list[dict],
        max_tokens: int = 1024,
        temperature: float = 0.3,
    ) -> str:
        """
        Chat-style generation using message dicts via Ollama.
        """
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens
            }
        }
        
        try:
            response = requests.post(f"{self.api_url}/chat", json=payload)
            response.raise_for_status()
            return response.json().get("message", {}).get("content", "").strip()
        except Exception as e:
            return f"Error connecting to Ollama: {str(e)}"
