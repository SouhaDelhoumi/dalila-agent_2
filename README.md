# Dalila — agent IA de l'AFI (hackathon AGENTIC)

Projet complet en **deux blocs** qui s'ajoutent à votre application Laravel 8 existante sans la remplacer :

| Dossier | Contenu | Rôle |
|---|---|---|
| `service/` | Service **Python / FastAPI** | Le cerveau : langues, ontologie OWL/RDF, recherche en base, services AFI, voix, sources web, apprentissage |
| `laravel/` | Fichiers à copier dans votre projet | Pont HTTP, routes, widget (texte + voix), back-office, migrations, tâches planifiées |
| `docs/GUIDE_DETAILLE.md` | **Explication complète** | Architecture, rôle de chaque fichier, correspondance avec les exigences BF/BNF, limites |

Si le service Python est arrêté ou désactivé (`DALILA_AGENT_ENABLED=false`), Laravel répond comme avant avec votre ancien `ChatService`.

## Démarrage rapide (5 minutes, sans Laravel ni MariaDB)

```bash
cd service
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt pytest
python scripts/sqlite_from_dump.py ../afi.sql dalila_dev.sqlite      # convertit votre dump en SQLite de test
python scripts/demo_cli.py dalila_dev.sqlite                          # discutez avec Dalila dans le terminal
AFI_DUMP=../afi.sql pytest -q                                         # 36 tests
python scripts/run_eval.py dalila_dev.sqlite                          # score de compréhension (jeu de test)
```

Exemples à taper : `n7eb 9at3a 3000 m2 f Sfax` · `Lot de 3000 m² près d'un port, moins cher possible` ·
`La banque me demande un papier pour mon prêt` · `3andi projet sardine` · `Ich möchte ein Grundstück in Sousse`.

## Mise en production

1. **Base** : `mysql afi < service/sql/001_dalila_agent.sql` (5 petites tables ajoutées ; les 6 tables `chatbot_*` existantes ne changent pas). *Ou* copier la migration Laravel (`laravel/database/migrations`) — l'un des deux.
2. **Service Python** : `cp service/.env.example service/.env`, renseigner `DB_URL`, `SERVICE_TOKEN`, `ADMIN_TOKEN`, `LLM_PROVIDER`…, puis `docker compose up -d` (ou `uvicorn dalila.main:app --port 8010`). Écoute en local uniquement.
3. **Laravel** : copier `laravel/*` dans le projet, ajouter au `.env` : `DALILA_AGENT_URL`, `DALILA_SERVICE_TOKEN`, `DALILA_ADMIN_TOKEN` (mêmes valeurs que `service/.env`), `require __DIR__.'/dalila.php';` dans `routes/web.php`, coller `Kernel.snippet.php` dans `schedule()`, et `@include('carte.partials.dalila_widget')` dans la vue de la carte. **Adapter** `ChatbotAgentController` à votre `ChatService` (hypothèse : `App\Services\ChatService::handle(array): array`). PHP ≥ 8.0 requis (promotion de propriétés).
4. **HTTPS obligatoire** pour le micro (les navigateurs l'exigent).
5. Côté carte, écouter `dalila:open-zone`, `dalila:open-lot`, `dalila:action` pour ouvrir la fiche d'une zone/lot ou pré-remplir la demande.
