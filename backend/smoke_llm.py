import asyncio
from typing import Literal

from pydantic import BaseModel

from app.llm.client import LLMError, generate_structured


class SmokeResult(BaseModel):
    status: Literal["ok"]


async def main() -> None:
    try:
        result = await generate_structured(
            system_prompt="Return a JSON object with status equal to ok.",
            user_prompt='Return {"status":"ok"}.',
            response_model=SmokeResult,
        )
    except LLMError as error:
        print(f"FAIL: {error.code} - {error.message}")
        raise SystemExit(1) from None

    print(f"PASS: {result.model_dump_json()}")


if __name__ == "__main__":
    asyncio.run(main())