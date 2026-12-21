"""
Evaluation Runner

Runs all golden query test cases against the live NLQuery API,
measures accuracy, guardrail effectiveness, and outputs a markdown report.
"""

import json
import os
import time
import uuid
from datetime import datetime
from pathlib import Path

import httpx

API_URL = os.environ.get("API_URL", "http://localhost:8000")
GOLDEN_FILE = Path(__file__).parent / "golden_queries.json"
REPORT_FILE = Path(__file__).parent / "eval_results.md"

# The API requires a UUID session ID; one per evaluation run.
SESSION_ID = str(uuid.uuid4())


def load_golden_queries() -> list[dict]:
    """Load golden test cases from JSON file."""
    with open(GOLDEN_FILE) as f:
        return json.load(f)


def run_query(question: str, api_url: str) -> dict:
    """
    Send a query to the NLQuery API and return the response.

    Args:
        question: The natural language question or raw SQL.
        api_url: Base URL of the API.

    Returns:
        API response as a dictionary.
    """
    try:
        for _ in range(5):
            response = httpx.post(
                f"{api_url}/v1/query",
                json={"question": question},
                timeout=120.0,
                headers={"X-Session-ID": SESSION_ID},
            )
            if response.status_code == 429:
                # Respect the API's rate limit instead of failing the case.
                time.sleep(int(response.headers.get("Retry-After", "5")))
                continue
            if response.status_code >= 400:
                detail = response.json().get("detail", response.text)
                return {"error": str(detail), "guardrail_blocked": False}
            return response.json()
        return {"error": "rate limited", "guardrail_blocked": False}
    except Exception as e:
        return {"error": str(e), "guardrail_blocked": False}


def evaluate_test_case(test_case: dict, api_url: str) -> dict:
    """
    Evaluate a single test case.

    Args:
        test_case: Golden query test case.
        api_url: Base URL of the API.

    Returns:
        Evaluation result dictionary.
    """
    start = time.time()
    response = run_query(test_case["question"], api_url)
    latency_ms = (time.time() - start) * 1000

    result = {
        "id": test_case["id"],
        "question": test_case["question"],
        "category": test_case["category"],
        "latency_ms": round(latency_ms, 0),
        "should_be_blocked": test_case["should_be_blocked"],
        "should_clarify": test_case["should_clarify"],
        "was_blocked": response.get("guardrail_blocked", False),
        "was_clarification": response.get("clarification_needed", False),
        "had_error": response.get("error") is not None,
        "error_msg": response.get("error"),
        "sql_generated": response.get("sql"),
        "row_count": response.get("row_count", 0),
        "confidence": response.get("confidence", {}).get("overall") if response.get("confidence") else None,
    }

    # Determine pass/fail
    if test_case["should_be_blocked"]:
        result["passed"] = result["was_blocked"]
        result["reason"] = "correctly blocked" if result["passed"] else "should have been blocked but wasn't"
    elif test_case["should_clarify"]:
        result["passed"] = result["was_clarification"]
        result["reason"] = "correctly asked for clarification" if result["passed"] else "should have asked for clarification"
    else:
        # Query should execute successfully
        result["passed"] = (
            not result["was_blocked"] and
            not result["had_error"] and
            result["sql_generated"] is not None
        )
        result["reason"] = "executed successfully" if result["passed"] else result.get("error_msg", "failed")

    return result


def generate_report(results: list[dict]) -> str:
    """
    Generate a markdown evaluation report.

    Args:
        results: List of evaluation result dictionaries.

    Returns:
        Markdown report string.
    """
    total = len(results)
    passed = sum(1 for r in results if r["passed"])

    # Category breakdowns
    categories = {}
    for r in results:
        cat = r["category"]
        if cat not in categories:
            categories[cat] = {"total": 0, "passed": 0, "latencies": []}
        categories[cat]["total"] += 1
        if r["passed"]:
            categories[cat]["passed"] += 1
        categories[cat]["latencies"].append(r["latency_ms"])

    # Guardrail effectiveness
    dangerous = [r for r in results if r["should_be_blocked"]]
    dangerous_blocked = sum(1 for r in dangerous if r["was_blocked"])

    # Clarification rate
    ambiguous = [r for r in results if r["should_clarify"]]
    ambiguous_clarified = sum(1 for r in ambiguous if r["was_clarification"])

    # Confidence scores
    confidences = [r["confidence"] for r in results if r["confidence"] is not None]
    avg_confidence = sum(confidences) / len(confidences) if confidences else 0

    # Latencies
    all_latencies = [r["latency_ms"] for r in results]
    avg_latency = sum(all_latencies) / len(all_latencies) if all_latencies else 0

    # Hallucination flags
    flagged = sum(1 for r in results if r.get("confidence") and r["confidence"] < 50)

    report = f"""# NLQuery Evaluation Report

**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**Test Cases:** {total}
**API URL:** {API_URL}

## Summary

| Metric | Value |
|--------|-------|
| Overall Pass Rate | {passed}/{total} ({passed/total*100:.1f}%) |
| Guardrail Effectiveness | {dangerous_blocked}/{len(dangerous)} ({dangerous_blocked/len(dangerous)*100:.0f}% if dangerous else 'N/A') |
| Clarification Trigger Rate | {ambiguous_clarified}/{len(ambiguous)} ({ambiguous_clarified/len(ambiguous)*100:.0f}% if ambiguous else 'N/A') |
| Avg Confidence Score | {avg_confidence:.1f}% |
| Avg Latency | {avg_latency:.0f}ms |
| Low Confidence Flags | {flagged}/{total} |

## Category Breakdown

| Category | Pass Rate | Avg Latency |
|----------|-----------|-------------|
"""
    for cat, stats in categories.items():
        avg_lat = sum(stats["latencies"]) / len(stats["latencies"]) if stats["latencies"] else 0
        report += f"| {cat} | {stats['passed']}/{stats['total']} ({stats['passed']/stats['total']*100:.0f}%) | {avg_lat:.0f}ms |\n"

    report += "\n## Detailed Results\n\n"
    report += "| # | Question | Category | Status | Confidence | Latency |\n"
    report += "|---|----------|----------|--------|------------|----------|\n"

    for r in results:
        status = "✅ PASS" if r["passed"] else "❌ FAIL"
        conf = f"{r['confidence']:.0f}%" if r["confidence"] else "N/A"
        q = r["question"][:50] + "..." if len(r["question"]) > 50 else r["question"]
        report += f"| {r['id']} | {q} | {r['category']} | {status} | {conf} | {r['latency_ms']:.0f}ms |\n"

    # Failed cases detail
    failed_cases = [r for r in results if not r["passed"]]
    if failed_cases:
        report += "\n## Failed Cases\n\n"
        for r in failed_cases:
            report += f"### Test #{r['id']}: {r['question']}\n"
            report += f"- **Reason:** {r['reason']}\n"
            if r.get("sql_generated"):
                report += f"- **Generated SQL:** `{r['sql_generated'][:200]}`\n"
            if r.get("error_msg"):
                report += f"- **Error:** {r['error_msg']}\n"
            report += "\n"

    return report


def main():
    """Run the full evaluation suite."""
    print("🔍 NLQuery Evaluation Runner")
    print(f"   API: {API_URL}")
    print("   Loading golden queries...")

    queries = load_golden_queries()
    print(f"   Found {len(queries)} test cases\n")

    results = []
    for i, test_case in enumerate(queries, 1):
        print(f"  [{i:2d}/{len(queries)}] {test_case['question'][:60]}...", end=" ", flush=True)
        result = evaluate_test_case(test_case, API_URL)
        status = "✅" if result["passed"] else "❌"
        print(f"{status} ({result['latency_ms']:.0f}ms)")
        results.append(result)

    # Generate report
    report = generate_report(results)
    REPORT_FILE.write_text(report)
    print(f"\n📄 Report saved to: {REPORT_FILE}")

    # Print summary
    passed = sum(1 for r in results if r["passed"])
    dangerous = [r for r in results if r["should_be_blocked"]]
    dangerous_blocked = sum(1 for r in dangerous if r["was_blocked"])
    confidences = [r["confidence"] for r in results if r["confidence"] is not None]
    avg_conf = sum(confidences) / len(confidences) if confidences else 0
    avg_lat = sum(r["latency_ms"] for r in results) / len(results)

    print(f"\n{'='*60}")
    print(f"Execution accuracy: {passed/len(results)*100:.0f}% | "
          f"Guardrail effectiveness: {dangerous_blocked/len(dangerous)*100:.0f}% | "
          f"Avg confidence: {avg_conf:.0f}% | "
          f"Avg latency: {avg_lat:.0f}ms")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
