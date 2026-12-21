"""FinanceBot application entry point."""

import os

from financebot.agent.orchestrator import run_demo_queries


def main() -> None:
    """Run the demo when OpenAI configuration is available."""
    if not os.getenv("OPENAI_API_KEY"):
        print(
            "OPENAI_API_KEY is not set. Set it in your environment "
            "before running the live FinanceBot demo."
        )
        return

    run_demo_queries()


if __name__ == "__main__":
    main()
