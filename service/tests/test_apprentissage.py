import pytest

from dalila.apprentissage import publisher
from dalila.semantique.ontology import Ontology


def _simule(db, mot, concept_phrase, n):
    """n sessions où `mot` n'est pas compris, puis le visiteur reformule avec un mot connu."""
    for i in range(n):
        sid = f"learn-{mot}-{i}"
        a = db.execute("INSERT INTO chatbot_logs (session_id, question, answer, lang, provider, success, "
                       "flagged_as_incomplete, traite, created_at) VALUES (%s,%s,'','tn','inconnu',1,1,0,CURRENT_TIMESTAMP)",
                       (sid, f"n7eb {mot} barcha"))
        db.execute("INSERT INTO chatbot_agent_meta (log_id, script, confidence, comprise) VALUES (%s,'latn',0.5,0)", (a,))
        b = db.execute("INSERT INTO chatbot_logs (session_id, question, answer, lang, provider, success, "
                       "flagged_as_incomplete, traite, created_at) VALUES (%s,%s,'','tn','zone',1,0,0,CURRENT_TIMESTAMP)",
                       (sid, concept_phrase))
        db.execute("INSERT INTO chatbot_agent_meta (log_id, script, confidence, comprise) VALUES (%s,'latn',0.9,1)", (b,))


def test_apprentissage_publie_puis_annule(db):
    onto = Ontology(db)
    assert onto.concepts_of("lawej 7aja") == []
    _simule(db, "glarbou", "terrain a sfax", 3)               # 3 sessions distinctes : seuil atteint
    _simule(db, "zorgui", "terrain a sfax", 2)                # 2 sessions : pas assez → en attente
    out = publisher.run_learning(db, onto)
    labels = [p["label"] for p in out["publies"]]
    assert "glarbou" in labels and "zorgui" not in labels
    assert "zorgui" in [x["label"] for x in out["en_attente"]]
    assert "lot" in onto.concepts_of("glarbou")               # appris immédiatement, sans validation humaine
    aid = out["publies"][0]["id"]
    row = db.one("SELECT controle, version_publiee FROM chatbot_onto_additions WHERE id=%s", (aid,))
    assert "non_regression" in row["controle"] and row["version_publiee"] >= 2   # journal complet
    assert publisher.rollback(db, onto, aid)                  # annulation en un appel
    assert "lot" not in onto.concepts_of("glarbou")


def test_on_n_apprend_pas_un_prix(db):
    from dalila.apprentissage.candidates import Candidate
    from dalila.apprentissage import checks
    from dalila.apprentissage.evaluate import score
    onto = Ontology(db)
    c = Candidate("synonyme", "lot", "prix 100 dt", "tn_latn", {"a", "b", "c"})
    res = checks.run_checks(c, onto, db, score)
    assert not checks.passed(res) and not res["pas_de_donnee_metier"][0]
