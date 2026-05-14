"""
Eval harness — runs the full pipeline against labeled (resume, JD) pairs
and measures critic precision/recall, gap analyst agreement, and latency.

Usage:
    python -m eval.harness --pairs eval/data/ --output eval/results.json
"""
import asyncio
import json
import time
from pathlib import Path


async def run_eval(pairs_dir: str, output_path: str) -> dict:
    pairs = list(Path(pairs_dir).glob("*.json"))
    results = []

    for pair_path in pairs:
        pair = json.loads(pair_path.read_text())
        result = await _eval_pair(pair)
        results.append(result)

    metrics = _aggregate(results)
    Path(output_path).write_text(json.dumps({"metrics": metrics, "pairs": results}, indent=2))
    return metrics


async def _eval_pair(pair: dict) -> dict:
    from candor.graph import compiled_graph, CandorState
    import uuid

    run_id = str(uuid.uuid4())
    state: CandorState = {
        "resume_text": pair["resume"],
        "jd_text": pair["jd"],
        "preset": "hybrid",
        "run_id": run_id,
        "parsed_resume": None,
        "parsed_jd": None,
        "ats_report": None,
        "gap_report": None,
        "company_context": None,
        "tailor_suggestions": None,
        "interview_prep": None,
        "cover_letter_drafts": None,
        "outreach_drafts": None,
        "learning_path": None,
        "critic_report": None,
        "critic_flags": [],
        "retry_count": 0,
        "errors": [],
    }

    start = time.time()
    final = await compiled_graph.ainvoke(state)
    latency = time.time() - start

    critic_report = final.get("critic_report")
    injected = pair.get("injected_fabrications", [])

    caught = 0
    false_positives = 0
    if critic_report:
        unsupported = [v["claim_text"] for v in critic_report.get("verdicts", []) if v["verdict"] == "unsupported"]
        caught = sum(1 for fab in injected if any(fab in u for u in unsupported))
        false_positives = len(unsupported) - caught

    return {
        "pair_id": pair.get("id", "unknown"),
        "latency_s": round(latency, 1),
        "alignment_score": final.get("gap_report", {}).get("alignment_score"),
        "critic_caught": caught,
        "critic_injected": len(injected),
        "critic_false_positives": false_positives,
    }


def _aggregate(results: list[dict]) -> dict:
    total_injected = sum(r["critic_injected"] for r in results)
    total_caught = sum(r["critic_caught"] for r in results)
    total_fp = sum(r["critic_false_positives"] for r in results)
    latencies = [r["latency_s"] for r in results]
    latencies.sort()

    recall = total_caught / total_injected if total_injected else 0
    precision = total_caught / (total_caught + total_fp) if (total_caught + total_fp) else 0
    p50 = latencies[len(latencies) // 2] if latencies else 0
    p95 = latencies[int(len(latencies) * 0.95)] if latencies else 0

    return {
        "critic_recall": round(recall, 3),
        "critic_precision": round(precision, 3),
        "latency_p50_s": p50,
        "latency_p95_s": p95,
        "pairs_evaluated": len(results),
    }


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--pairs", default="eval/data/")
    parser.add_argument("--output", default="eval/results.json")
    args = parser.parse_args()
    metrics = asyncio.run(run_eval(args.pairs, args.output))
    print(json.dumps(metrics, indent=2))
