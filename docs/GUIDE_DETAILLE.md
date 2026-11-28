# Guide détaillé du projet Dalila

## 1. Idée générale

Un visiteur écrit ou parle (tunisien en lettres arabes ou en arabizi, algérien, libyen, arabe standard, français, anglais, allemand, turc). Voici ce qui se passe, dans l'ordre :

```
Navigateur ──▶ Laravel (/carte/chatbot) ──▶ Service Python (FastAPI)
                  │ (repli si panne)              │
                  ▼                               ├─ 1. langue + écriture      (langue/)
            ancien ChatService                    ├─ 2. compréhension          (semantique/)
                                                  ├─ 3. décision (outil)       (agent/)
                                                  ├─ 4. faits EN BASE          (traitement/)
                                                  ├─ 5. rédaction + contrôle   (langue/, agent/guard.py)
                                                  └─ 6. journal                (chatbot_logs)
```

**Principe directeur (BNF1)** : le modèle d'IA n'invente jamais un chiffre. Les zones, lots, prix et frais sont lus en base ou dans les fiches validées, la phrase est construite par des gabarits dans la langue du visiteur, et si un moteur d'IA est utilisé (pour traduire un contenu), sa sortie est **comparée** aux faits (chiffres, liens, balises) et rejetée au moindre écart.

## 2. Les 8 parties du service Python (`service/dalila/`)

### 2.1 `communication/` — format des réponses (BF5)
`tags.py` définit les balises `[[ZONE:id:nom]]`, `[[LOT:id:nom]]`, `[[CHOIX:texte]]`, `[[PDF:url:libellé]]`. Avant toute reformulation, `protect()` les remplace par des jetons ⟦T0⟧… puis `restore()` les remet : zones cliquables et boutons survivent dans les 8 langues. `strip()` les retire pour la lecture vocale.

### 2.2 `langue/` — langue, écriture, gabarits (BF1, BF2, BF3, BF4)
- `normalize.py` : minuscules, accents latins retirés, voyelles arabes retirées, variantes d'alef (أإآ→ا), chiffres arabes-indiens → 0-9.
- `arabizi.py` : repère un mot arabizi (3 = ع, 7 = ح, 9 = ق…) sans le confondre avec « 3000 », « m2 », « GP1 », et le convertit en lettres arabes (dictionnaire + règles).
- `detect.py` : détection par marqueurs pondérés (forts = propres à un dialecte, faibles = partagés). Distingue tn/dz/ly/ar à l'écrit arabe, détecte l'arabizi, gère le mélange dialecte + français. Un message trop court retombe sur la langue de l'interface.
- `templates.py` : toutes les phrases fixes dans les 8 langues, **avec écriture arabe et arabizi** pour le tunisien (question en arabizi → réponse en arabizi). Dialectes sans gabarit → repli tunisien/arabe standard.
- `rewrite.py` : traduction contrôlée d'un contenu français (fiches, sources) vers la langue du visiteur ; si le moteur d'IA est absent ou infidèle, le texte français est renvoyé **avec une mention** (« Contenu officiel en français »).

### 2.3 `semantique/` — ontologie OWL/RDF et sens (BF16, BF17, BF19, BF20, BNF19)
- `seed.py` : la graine — **51 concepts** dans les **9 familles** (Lieu, Lot, Secteur, Commodité, Démarche, Incitation, Organisme, Projet, ServiceAFI) + intentions techniques, avec synonymes fr/en/ar/tn(arabe+arabizi)/dz/ly/de/tr et relations (`regulatedBy`, `needsCommodity`, `suggestsService`, `incentive`).
- `ontology.py` : charge la graine, **les 24 gouvernorats et les zones visibles lues en base** (le graphe ne garde que `afi:zoneId`/`afi:dbRef` : prix et disponibilités restent en base), et les ajouts appris publiés. Il reconnaît les concepts d'une phrase (plus longue expression d'abord, préfixes arabes « بالميناء », fautes de frappe « Kairouen »), exporte en **Turtle** (OWL 2, libellés balisés `"أرض"@aeb`, `"9at3a"@aeb-Latn`, `@arq`, `@ayl`), répond en **SPARQL 1.1** (rdflib), lance un **raisonneur OWL 2 RL** (owlrl), contrôle la cohérence (libellé ambigu, relation vers un mauvais type, famille absente) et fournit `advise()` : pêche → APIA + port, avec le chemin du graphe comme explication.
- `embed.py` + `search.py` : similarité sémantique sans modèle lourd. Avant de vectoriser (TF-IDF en Python pur), chaque expression reconnue est remplacée par son concept : « terrain », « plot », « أرض », « 9at3a » deviennent le même jeton `c_lot`. Une question tunisienne retrouve ainsi une fiche française. Option `EMBEDDING_BACKEND=st` : embeddings multilingues sentence-transformers.

### 2.4 `traitement/` — les données de l'AFI (BNF1)
- `db.py` : MariaDB en production, SQLite en dev (même code).
- `lots.py` : zones visibles + lots disponibles + surfaces en **une requête agrégée** ; choix du lot le plus ajusté ≥ surface demandée, sinon regroupement (≤ 3 lots, à vérifier) ; prix total = surface × `prixunitaire` (arithmétique sur la donnée AFI, hors aides) ; filtre budget, tri « moins cher », zone de développement régional.
- `proximite.py` : zones triées par distance à un port/aéroport/gare/autoroute (table `zone_commodites`), ou présence d'un réseau (gaz, électricité, eau…).
- `services.py` : les **8 services** (acquisition avec ses 2 régimes, enchères, situation foncière, hypothèque, mainlevée, acte de précision, autorisation de vente, copie conforme). Les rubriques (conditions, pièces, étapes, frais, lieu, lien) sont **extraites des fiches 12-25 de `chatbot_connaissances`** ; une rubrique absente reste vide et la réponse dit « non précisé dans la source » (BF23). `candidates()` + `suggestsService` permettent le guidage par choix sans connaître le nom du service : « la banque me demande un papier » → boutons *Hypothèque* / *Situation foncière* (BF22).

### 2.5 `agent/` — le chef d'orchestre (BF4, BF6, BF10, BF11, BF24)
- `extract.py` : surface (« 3 000 m² », « 2 hectares », « م² »), budget, lieu, commodité, « moins cher », secteur, service — identique quelle que soit la langue.
- `orchestrator.py` : route la demande (délégation à l'existant pour l'étude de projet, pré-remplissage d'acquisition avec `confirmation_requise`, service, contact, conseil par le graphe, recherche, connaissances/sources), complète les critères avec l'historique et le contexte de la page, écrit le journal (questions **anonymisées**). Le « raisonnement à outils » est **déterministe** : un plan (proximité → filtre budget → tri prix) est exécuté outil par outil — reproductible et sans invention possible. Aucun cas ne produit un message d'erreur brut.
- `guard.py` : comparaison des chiffres source/sortie, neutralisation des textes qui ressemblent à des ordres (injection), anonymisation (téléphone, e-mail, CIN, RNE, nom annoncé).
- `llm.py` : Gemini ou Ollama ou aucun, par configuration.

### 2.6 `voix/` — parole (BF7, BF8, BF9, BF13, BNF3, BNF4, BNF8)
`stt.py` (Azure Speech REST, Whisper local, ou navigateur), `tts.py` (Azure Neural TTS : `ar-TN`, `ar-DZ`, `ar-LY`, `ar-SA`, `fr-FR`, `en-US`, `de-DE`, `tr-TR`, ou navigateur), `base.py` (`prepare_for_tts` : balises retirées, « m² » → « mètres carrés », « DT » → « dinars », arabizi → lettres arabes avant lecture). Panne d'un moteur → réponse 503 `{fallback: "browser"}` et le navigateur prend le relais. **L'audio ne touche jamais le disque.**

### 2.7 `sources/` — sources web (BF14, BF15, BNF14)
Les URL sont dans `chatbot_sources` (150 lignes déjà : TIA, SICAD, FIPA, APII, APIA). `fetcher.py` lit HTML et PDF (pypdf), détecte captcha/blocage/page vidée, **conserve l'ancienne version en cas d'échec**, assainit le texte, enregistre l'état dans `chatbot_source_status`. Ajout/suppression/relance depuis l'API admin. Les sources ne répondent qu'aux questions générales ; zones/prix/disponibilités viennent toujours de la base.

### 2.8 `apprentissage/` — apprendre seul, sans danger (BF12, BF18, BF19, BF21, BNF15-18)
1. `candidates.py` : repère les questions non comprises ou mal notées (liste pour l'AFI, BF12) et propose un **synonyme** quand, dans une même session, un mot inconnu est suivi d'une reformulation reliée à **un seul** concept. Un mot inconnu parmi plusieurs inconnus n'est jamais appris.
2. `checks.py` : l'ajout n'est publié que si **tous** ces contrôles passent : ≥ 3 sessions distinctes · aucun chiffre/prix/statut/condition dans le libellé · concept cible existant · pas de conflit avec un autre concept · aucune donnée personnelle · ontologie toujours cohérente · **non-régression** sur le jeu de test (`evaluate.py`, 25 questions dans les 8 langues).
3. `publisher.py` : publication immédiate sans validation humaine, **journal complet** (origine, date, résultat de chaque contrôle), **version Turtle** enregistrée à chaque changement, **annulation en un appel** (`rollback`) : l'ajout n'est plus utilisé dès la réponse suivante.

## 3. Intégration Laravel (`laravel/`)
- `AgentClient.php` : appels HTTP ; toute erreur → `null` → repli sur l'ancien module.
- `ChatbotAgentController.php` : validation (500 caractères, 20 messages), appel de l'agent, **délégation** à vos modules existants pour l'étude de projet (message ramené en français pivot, réponse reformulée sous contrôle).
- `dalila-agent.js` : widget sans dépendance : sélecteur de 8 langues, RTL automatique, zones/lots cliquables (rendu par `textContent`, donc sans risque XSS), boutons de choix, 👍/👎, **micro** (consentement, navigateur ou serveur, bascule automatique), **lecture** (mp3 serveur ou voix du navigateur), **conversation vocale continue** (arrêt après 3 silences ou touche Échap).
- `AgentAdminController` + vue Blade : réglages (moteurs, langues actives — le français ne peut pas être désactivé), questions non comprises, journal d'apprentissage avec bouton « Annuler », état des sources.
- `Kernel.snippet.php` : relecture hebdomadaire des sources, apprentissage nocturne.

## 4. Ce que j'ai vérifié, et ce que je n'ai PAS pu vérifier

**Exécuté et testé ici** (36 tests, sur votre vrai `afi.sql` : 185 zones, 6 579 lots) : détection de langue (9 cas), arabizi, balises, exactitude des chiffres, anonymisation, injection, ontologie (cohérence, 9 familles, export Turtle), extraction, recherche réelle (chaque lot cité existe et couvre la surface), prix total recalculé, tri par distance, réponse en arabizi, services et boutons, cohérence des zones/lots entre **7 formulations dans 6 langues**, apprentissage publié puis annulé, refus d'apprendre un prix. Jeu de test de compréhension : 100 %. Syntaxe JavaScript vérifiée.

**Non exécuté ici** (environnement sans réseau ni ces paquets) :
- l'API FastAPI (`main.py`, `admin/api.py`) : syntaxe vérifiée seulement — à lancer une fois ;
- **rdflib/owlrl** : SPARQL, raisonneur et re-lecture du Turtle ne sont pas testés (le Turtle est généré et son contenu testé, pas parsé) ;
- Gemini, Azure Speech, Whisper, Ollama : aucun appel réel (clés absentes) ;
- le code PHP/Blade : non exécuté (pas de Laravel ici) ; à adapter à vos noms de classes ;
- MariaDB : testé en SQLite ; les requêtes sont portables mais à confirmer ;
- BNF3 (reconnaissance ≤ 4 s) et BNF2 (≤ 35 s) : à mesurer en vrai avec vos moteurs.

## 5. Points de vigilance sur vos données (à valider avec l'AFI)
1. **« Lot disponible »** : le dump ne contient pas les vues `carte_v_*`. J'ai posé l'hypothèse `LOT_ETAT = 1 ET sans promoteur ET surface > 0` (variable `LOT_DISPONIBLE_SQL`). Elle donne **747 lots** dans les zones visibles, alors que votre présentation parle de ~720 : à rapprocher de `carte_v_lots`.
2. **Zone fictive 88888** (« Gabes I & II & III », 154 lots, distance 0 km, sans prix) : à vérifier ou exclure.
3. **Prix** : certaines zones n'ont pas de `prixunitaire` → « prix non communiqué » (jamais estimé).
4. **Gouvernorats** : ids déduits des noms de zones (ex. 6 = Bizerte, 20 = Sfax), table absente du dump.
5. Gabarits et synonymes **tunisien, algérien, libyen** : premier jet, à faire relire par des locuteurs natifs ; les relations secteur → organisme/commodité sont des hypothèses métier (`provenance = seed`).

## 6. Licences et coûts (BNF12) — à confirmer avant production
| Composant | Licence | Coût |
|---|---|---|
| FastAPI, PyMySQL, faster-whisper | MIT | gratuit |
| uvicorn, rdflib, pypdf | BSD | gratuit |
| owlrl | licence logicielle W3C | gratuit |
| sentence-transformers, modèle MiniLM multilingue (option) | Apache-2.0 | gratuit (CPU) |
| Ollama (option) | MIT ; la licence du modèle (ex. Qwen) est propre à chaque modèle | gratuit, serveur à héberger |
| Gemini API (option) | conditions Google | facturation à l'usage, **tarif en vigueur à vérifier** |
| Azure Speech STT/TTS (option) | conditions Microsoft | à l'usage, avec un quota gratuit **à vérifier** |
| Navigateur (Web Speech API, `speechSynthesis`) | — | gratuit, qualité variable selon le dialecte |
Aucun composant obligatoire n'est payant : sans clé, l'agent fonctionne en gabarits + voix du navigateur.

## 7. Étendre sans coder
- Nouvelle langue/dialecte : ajouter les libellés dans `seed.py` (ou laisser l'apprentissage les proposer) et les phrases dans `templates.py`.
- Nouvelle source : API admin `POST /admin/sources` ou écran back-office.
- Nouveau service AFI : ajouter la fiche dans `chatbot_connaissances`, un concept `srv_*` dans `seed.py` et son numéro de fiche dans `traitement/services.py`.
- Changer de moteur : `LLM_PROVIDER`, `STT_PROVIDER`, `TTS_PROVIDER` (ou l'écran d'administration).

## 8. Lever les points non vérifiés (à faire chez vous)

Lancer d'abord `python service/scripts/verify_deployment.py` (11 contrôles automatiques : MariaDB, rdflib, SPARQL, owlrl, FastAPI, Gemini, Azure, Ollama, performance). Puis :

| Point | Comment le vérifier |
|---|---|
| API FastAPI | contrôle n°7 ; puis `curl -H "X-Service-Token: …" -d '{"message":"n7eb 9at3a f Sfax"}' -H 'Content-Type: application/json' localhost:8010/chat` |
| rdflib / owlrl / SPARQL | contrôles n°4, 5, 6 ; en cas d'échec du 4, le message indique la ligne Turtle fautive : corriger `Ontology.to_turtle()` |
| Gemini / Ollama | renseigner la clé dans `.env`, contrôles n°8 et 10 |
| Azure / Whisper | contrôle n°9 pour le TTS ; pour la STT, enregistrer un .wav 16 kHz et `curl -F audio=@q.wav -F lang=tn -H "X-Service-Token: …" localhost:8010/stt`, chronométrer (BNF3 ≤ 4 s) |
| PHP / Blade | `php -l` sur chaque fichier PHP ; `php artisan route:list` (les 6 routes doivent apparaître) ; `php artisan migrate` (ou le SQL) ; ouvrir la carte et tester le widget en 8 langues |
| MariaDB | contrôles n°1, 2, 3 avec `DB_URL=mysql://…` ; comparer le nombre de lots du contrôle n°2 à `carte_v_lots` |
| BNF2 / BNF3 | contrôle n°11 pour l'écrit ; la STT se chronomètre à la main (ci-dessus) |
