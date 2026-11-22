import json

from rule_benchmark import run_benchmark


if __name__ == "__main__":
    print(json.dumps({
        "evaluation_set": "curated synthetic rule behavior fixtures; not real-world accuracy",
        "metrics": run_benchmark(),
    }, indent=2))
