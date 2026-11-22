from .rule_benchmark import CATEGORIES, run_benchmark


def test_curated_synthetic_benchmark_cases():
    results = run_benchmark()
    assert set(results) == set(CATEGORIES)
    for category, metrics in results.items():
        assert metrics["tp"] == len(CATEGORIES[category]["positive"]), category
        assert metrics["tn"] == len(CATEGORIES[category]["negative"]), category
        assert metrics["fp"] == 0, category
        assert metrics["fn"] == 0, category
