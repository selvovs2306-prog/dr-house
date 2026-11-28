"""Stand-in for B's brain. Same output format as engine.diagnose.diagnose().
Before pharmacy data: viral_infection first. After atropine appears in medications: anticholinergic_toxicity first."""


def diagnose(case, kb=None, hypotheses=None):
    has_atropine = any("atropine" in m.get("name", "") for m in case.get("medications", []))
    if has_atropine:
        hyps = [
            {"disease": "anticholinergic_toxicity", "score": 0.81, "explains": ["f1", "f2", "f3", "f4", "f5"],
             "contradicts": [], "unexplained": [], "exposures": ["m1"],
             "evidence_chain": [
                 "Атропиновые капли начаты 10 ноября, симптомы с 12 ноября (через 2 дня)",
                 "Учащённое сердцебиение, затуманенное зрение, температура и сухая кожа вместе дают типичную картину",
                 "Объяснены все 5 симптомов"]},
            {"disease": "viral_infection", "score": 0.12, "explains": ["f1", "f3"], "contradicts": [],
             "unexplained": ["f2", "f4", "f5"], "exposures": [],
             "evidence_chain": ["Не объясняет зрение, сухую кожу и спутанность", "Симптоматическое лечение не помогло"]},
            {"disease": "arrhythmia", "score": 0.07, "explains": ["f1"], "contradicts": [],
             "unexplained": ["f2", "f3", "f4", "f5"], "exposures": [],
             "evidence_chain": ["Объясняет только сердцебиение"]},
        ]
        anchor = {"disease": "viral_infection", "unexplained": ["f2", "f4", "f5"], "verdict": "rejected"}
        conflicts = [{"between": ["f6", "m1"],
                      "note": "Пациент отрицает новые лекарства, но в аптечных записях есть атропиновые капли",
                      "effect": "Больше доверия аптечной записи (0.95), чем словам пациента (0.6)"}]
    else:
        hyps = [
            {"disease": "viral_infection", "score": 0.46, "explains": ["f1", "f3"], "contradicts": [],
             "unexplained": ["f2", "f4", "f5"], "exposures": [],
             "evidence_chain": ["Температура и общее недомогание подходят", "Не объясняет зрение, сухую кожу, спутанность"]},
            {"disease": "arrhythmia", "score": 0.27, "explains": ["f1"], "contradicts": [],
             "unexplained": ["f2", "f3", "f4", "f5"], "exposures": [],
             "evidence_chain": ["Объясняет только сердцебиение"]},
            {"disease": "anticholinergic_toxicity", "score": 0.27, "explains": ["f1", "f2", "f3", "f4", "f5"], "contradicts": [],
             "unexplained": [], "exposures": [],
             "evidence_chain": ["Объясняет все 5 симптомов, но нет данных о приёме подходящих лекарств"]},
        ]
        anchor = {"disease": "viral_infection", "unexplained": ["f2", "f4", "f5"], "verdict": "confirmed"}
        conflicts = []
    return {"case_id": case["id"], "anchor": anchor, "hypotheses": hyps, "conflicts": conflicts,
            "next_best_test": {"code": "mydriasis", "separates": ["anticholinergic_toxicity", "viral_infection"]}}
