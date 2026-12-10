#!/usr/bin/env python3
"""Neutralized speed verifier: no measured official baseline X yet (recordman
source missing from the workbook, or not wired yet). Per the 08/12/2026 rules a
speed problem is NEVER measured against a stdlib/hand-written reference - only
against the best known world code compiled on the Reference Machine."""
import json
from pathlib import Path

OUT = Path("/out")
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "verdict.json").write_text(json.dumps({
    "correct": False,
    "speedup_vs_record": 0.0,
    "new_record": False,
    "points": 0,
    "log": "SOURCE MANQUANTE / baseline non mesuree : pas de baseline officielle X pour ce probleme "
           "(pas de code de recordman telechargeable dans le classeur, ou pas encore cable). "
           "Aucune mesure vs une reference stdlib n'est faite. Probleme temporairement non soumis. Signale a Thomas.",
}), encoding="utf-8")
print("baseline non mesuree - probleme non soumis (consignes 08/12/2026)", flush=True)
