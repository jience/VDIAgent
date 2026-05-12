import os
import logging
from langchain_openai import ChatOpenAI
from langchain_core.language_models import BaseChatModel

logger = logging.getLogger("vdiagent.llm_factory")

class LLMFactory:
    @staticmethod
    def get_llm() -> BaseChatModel:
        provider = os.getenv("LLM_PROVIDER", "openai").lower()
        model_name = os.getenv("LLM_MODEL", "gpt-4o")
        base_url = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
        api_key = os.getenv("LLM_API_KEY", "not-needed")

        logger.info(f"Initializing LLM provider: {provider}, model: {model_name}")

        # 大多数国产模型厂商（DeepSeek, GLM, Moonshot, MiniMax）均提供 OpenAI 兼容接口
        # 只要 URL 和 API Key 正确，使用 ChatOpenAI 即可无缝接入
        if provider in ["openai", "deepseek", "minimax", "glm", "moonshot", "ollama"]:
            return ChatOpenAI(
                model=model_name,
                base_url=base_url,
                api_key=api_key,
                streaming=True
            )
        elif provider == "anthropic":
            from langchain_anthropic import ChatAnthropic
            return ChatAnthropic(
                model=model_name,
                anthropic_api_key=api_key
            )
        else:
            raise ValueError(f"Unsupported LLM provider: {provider}")
