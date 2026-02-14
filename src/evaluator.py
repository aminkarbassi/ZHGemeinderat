"""RAG evaluation for Zurich Gemeinderat system.

Evaluates retrieval quality and answer accuracy using a test set of
questions with known answers derived from the data.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from openai import OpenAI

from src.config import DATA_DIR, PROCESSED_DIR
from src.rag import ask
from src.retriever import retrieve

logger = logging.getLogger(__name__)

# Test questions with expected attributes (built from the actual data)
TEST_QUESTIONS = [
    {
        "question": "Wie hat die SP bei der Abstimmung über die Verordnung über Energiekostenzulagen (VEZ) abgestimmt?",
        "expected_gr_nr": "2022/606",
        "expected_keywords": ["Ja", "SP"],
        "category": "voting_by_party",
    },
    {
        "question": "Was ist das Geschäft 2022/179 über den Umbau der Schulanlage Rebhügel?",
        "expected_gr_nr": "2022/179",
        "expected_keywords": ["Schulanlage", "Rebhügel", "Weisung"],
        "category": "geschaeft_info",
    },
    {
        "question": "Welche Postulate wurden zum Thema Velo eingereicht?",
        "expected_keywords": ["Velo", "Postulat"],
        "category": "topic_search",
    },
    {
        "question": "Wer hat beim Geschäft 2023/503 über Veloförderung mit Nein gestimmt?",
        "expected_gr_nr": "2023/503",
        "expected_keywords": ["Nein", "Velo"],
        "category": "individual_votes",
    },
    {
        "question": "Welche Geschäfte hat das Sicherheitsdepartement eingereicht?",
        "expected_keywords": ["Sicherheitsdepartement"],
        "category": "department_search",
    },
]


def evaluate_retrieval(n_results: int = 10) -> dict:
    """Evaluate retrieval quality on test questions.

    Measures:
    - Hit rate: fraction of questions where expected GR-Nr is in retrieved chunks
    - Keyword recall: fraction of expected keywords found in retrieved text
    """
    results = []

    for tq in TEST_QUESTIONS:
        chunks = retrieve(tq["question"], n_results=n_results)
        retrieved_text = " ".join(c["text"] for c in chunks)
        retrieved_gr_nrs = {c["metadata"].get("gr_nr", "") for c in chunks}

        # Check GR-Nr hit
        gr_nr_hit = False
        if "expected_gr_nr" in tq:
            gr_nr_hit = tq["expected_gr_nr"] in retrieved_gr_nrs

        # Check keyword recall
        keywords_found = 0
        for kw in tq["expected_keywords"]:
            if kw.lower() in retrieved_text.lower():
                keywords_found += 1
        keyword_recall = keywords_found / len(tq["expected_keywords"]) if tq["expected_keywords"] else 1.0

        results.append({
            "question": tq["question"],
            "category": tq["category"],
            "gr_nr_hit": gr_nr_hit,
            "keyword_recall": keyword_recall,
            "n_chunks": len(chunks),
            "retrieved_gr_nrs": sorted(retrieved_gr_nrs),
        })

    # Aggregate metrics
    questions_with_gr_nr = [r for r in results if any(
        "expected_gr_nr" in tq for tq in TEST_QUESTIONS
        if tq["question"] == r["question"]
    )]
    hit_rate = sum(1 for r in results if r["gr_nr_hit"]) / max(
        sum(1 for tq in TEST_QUESTIONS if "expected_gr_nr" in tq), 1
    )
    avg_keyword_recall = sum(r["keyword_recall"] for r in results) / len(results)

    return {
        "hit_rate": hit_rate,
        "avg_keyword_recall": avg_keyword_recall,
        "per_question": results,
    }


def evaluate_answers(model: str = "gpt-4o") -> dict:
    """Evaluate end-to-end RAG answer quality using LLM-as-judge.

    For each test question, generates an answer and then uses the LLM
    to score it on relevance, accuracy, and completeness.
    """
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY required for answer evaluation.")

    client = OpenAI(api_key=api_key)
    results = []

    for tq in TEST_QUESTIONS:
        # Generate answer
        rag_result = ask(tq["question"], model=model)
        answer = rag_result["answer"]

        # LLM-as-judge scoring
        judge_prompt = f"""\
Bewerte die folgende Antwort auf die Frage über den Zürcher Gemeinderat.

Frage: {tq["question"]}

Erwartete Schlüsselwörter: {", ".join(tq["expected_keywords"])}
{"Erwartete GR-Nr: " + tq["expected_gr_nr"] if "expected_gr_nr" in tq else ""}

Antwort: {answer}

Bewerte auf einer Skala von 1-5:
1. Relevanz (ist die Antwort zur Frage relevant?):
2. Genauigkeit (sind die Fakten korrekt und mit Quellen belegt?):
3. Vollständigkeit (werden alle Aspekte der Frage beantwortet?):

Antworte NUR im JSON-Format:
{{"relevanz": <1-5>, "genauigkeit": <1-5>, "vollstaendigkeit": <1-5>, "kommentar": "<kurzer Kommentar>"}}
"""
        judge_response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": judge_prompt}],
            temperature=0.0,
            max_tokens=300,
        )

        judge_text = judge_response.choices[0].message.content.strip()
        try:
            scores = json.loads(judge_text)
        except json.JSONDecodeError:
            scores = {"relevanz": 0, "genauigkeit": 0, "vollstaendigkeit": 0, "kommentar": "Parse error"}

        results.append({
            "question": tq["question"],
            "category": tq["category"],
            "answer": answer,
            "scores": scores,
            "n_sources": len(rag_result["sources"]),
        })

    # Aggregate
    avg_scores = {
        "relevanz": sum(r["scores"].get("relevanz", 0) for r in results) / len(results),
        "genauigkeit": sum(r["scores"].get("genauigkeit", 0) for r in results) / len(results),
        "vollstaendigkeit": sum(r["scores"].get("vollstaendigkeit", 0) for r in results) / len(results),
    }

    return {
        "avg_scores": avg_scores,
        "per_question": results,
    }


def run_evaluation(eval_answers: bool = False, model: str = "gpt-4o") -> None:
    """Run full evaluation and print results."""
    print("=" * 60)
    print("RAG Evaluation - Zurich Gemeinderat")
    print("=" * 60)

    print("\n--- Retrieval Evaluation ---")
    retrieval_results = evaluate_retrieval()
    print(f"Hit Rate (GR-Nr found): {retrieval_results['hit_rate']:.0%}")
    print(f"Avg Keyword Recall:     {retrieval_results['avg_keyword_recall']:.0%}")

    for r in retrieval_results["per_question"]:
        status = "PASS" if r["keyword_recall"] >= 0.5 else "FAIL"
        print(f"  [{status}] {r['question'][:60]}... (keywords={r['keyword_recall']:.0%})")

    if eval_answers:
        print("\n--- Answer Evaluation (LLM-as-Judge) ---")
        answer_results = evaluate_answers(model=model)
        avg = answer_results["avg_scores"]
        print(f"Avg Relevanz:         {avg['relevanz']:.1f}/5")
        print(f"Avg Genauigkeit:      {avg['genauigkeit']:.1f}/5")
        print(f"Avg Vollständigkeit:  {avg['vollstaendigkeit']:.1f}/5")

        for r in answer_results["per_question"]:
            s = r["scores"]
            print(f"\n  Q: {r['question'][:60]}...")
            print(f"  Scores: R={s.get('relevanz',0)} G={s.get('genauigkeit',0)} V={s.get('vollstaendigkeit',0)}")
            print(f"  Comment: {s.get('kommentar', '')}")

    # Save results
    output_path = DATA_DIR / "evaluation_results.json"
    results_data = {"retrieval": retrieval_results}
    if eval_answers:
        results_data["answers"] = answer_results
    output_path.write_text(json.dumps(results_data, indent=2, ensure_ascii=False))
    print(f"\nResults saved to {output_path}")
