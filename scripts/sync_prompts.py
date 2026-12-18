"""Mirror the versioned local system prompts in Langfuse Prompt Management."""
from src.config import get_langfuse
from src.prompts import PROMPTS, VERSION

if __name__ == "__main__":
    client = get_langfuse()
    for name, prompt in PROMPTS.items():
        result = client.create_prompt(name=name, prompt=prompt, type="text",
                                      labels=["production"], tags=["repopilot", VERSION],
                                      commit_message="Mirror checked-in v1 prompt")
        print(name, result.version)
    client.flush()
