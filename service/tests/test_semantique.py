from dalila.agent.extract import extract
from dalila.apprentissage import evaluate
from dalila.semantique.ontology import Ontology


def test_ontologie_coherente_et_9_familles(db):
    o = Ontology(db)
    assert o.check_consistency() == []
    assert {c.famille for c in o.concepts.values()} >= {"Lieu", "Lot", "Secteur", "Commodite", "Demarche",
                                                         "Incitation", "Organisme", "Projet", "ServiceAFI"}


def test_meme_sens_dans_toutes_les_ecritures(db):
    o = Ontology(db)
    a = set(o.concepts_of("3andi projet sardine"))
    b = set(o.concepts_of("عندي مشروع سردين"))
    c = set(o.concepts_of("I have a fishing project"))
    assert {"projet", "peche"} <= a and {"projet", "peche"} <= b and {"projet", "peche"} <= c


def test_faute_de_frappe_sur_un_lieu(db):
    assert "gov_10" in Ontology(db).concepts_of("terrain à Kairouen")


def test_extraction_criteres(db):
    o = Ontology(db)
    q = extract("Lot de 3 000 m² près d'un port à Sfax, budget 100000 DT, le moins cher", o)
    assert (q.surface, q.budget, q.gouv_ids, q.commodites, q.proximite, q.moins_cher) == (
        3000, 100000.0, [20], ["port"], True, True)
    q = extract("أريد أرض مساحتها 2 هكتار", o)
    assert q.surface == 20000


def test_jeu_de_test_seuil(db):
    assert evaluate.score(Ontology(db)) >= 0.95


def test_export_turtle_bien_forme(db):
    ttl = Ontology(db).to_turtle()
    assert ttl.count("@prefix") == 6 and "owl:AllDisjointClasses" in ttl
    assert '"أرض"@aeb' in ttl and '"9at3a"@aeb-Latn' in ttl          # libellés balisés par langue
    for block in ttl.split("\n\n"):                                    # chaque bloc se termine par « . »
        assert block.rstrip().endswith(".")


def test_conseil_peche_organisme_et_port(db):
    adv = Ontology(db).advise("peche")
    assert adv["organismes"] == ["apia"] and "port" in adv["commodites"]
