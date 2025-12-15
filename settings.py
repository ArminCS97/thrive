from pydantic_settings import BaseSettings

class EnvVariables(BaseSettings):
    LANGSMITH_API_KEY: str
    LANGSMITH_PROJECT: str
    LANGSMITH_TRACING: bool = True
    LANGSMITH_ENDPOINT: str
    OPENAI_API_KEY: str
    SONNET_API_KEY: str

    class Config:
        env_file = ".env"

env_variables = EnvVariables()
