-- Migration MariaDB 10.11 : tables ajoutées par l'agent (les 6 tables chatbot_* existantes ne changent pas).
-- Idempotente (IF NOT EXISTS). Exécution : mysql -u... afi < sql/001_dalila_agent.sql

-- Métadonnées d'une réponse : alimente l'apprentissage (questions mal comprises, BF12/BF18)
CREATE TABLE IF NOT EXISTS chatbot_agent_meta (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  log_id BIGINT UNSIGNED NOT NULL,
  script VARCHAR(8) NOT NULL,             -- arab | latn
  confidence DECIMAL(3,2) NOT NULL DEFAULT 0,
  comprise TINYINT(1) NOT NULL DEFAULT 1, -- la question a-t-elle été comprise ?
  flags TEXT NULL,                         -- ex. {"injection": true}
  created_at TIMESTAMP NULL,
  KEY idx_log (log_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Ajouts appris : synonymes / concepts. Chaque ligne garde origine, date, résultat du contrôle (BNF15)
CREATE TABLE IF NOT EXISTS chatbot_onto_additions (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  kind VARCHAR(16) NOT NULL,              -- synonyme | concept
  concept_id VARCHAR(80) NOT NULL,
  label VARCHAR(255) NOT NULL,
  lang VARCHAR(12) NOT NULL DEFAULT 'tn_latn',
  famille VARCHAR(20) NULL,
  origine VARCHAR(255) NOT NULL,          -- ex. "3 sessions : 12,45,77" ou URL de source
  nb_sessions INT NOT NULL DEFAULT 0,
  controle TEXT NULL,                     -- JSON : résultat de chaque contrôle automatique
  status VARCHAR(10) NOT NULL DEFAULT 'publie',   -- publie | rejete | annule
  version_publiee INT NULL,
  annule_par VARCHAR(80) NULL,
  created_at TIMESTAMP NULL,
  updated_at TIMESTAMP NULL,
  KEY idx_status (status),
  UNIQUE KEY uq_add (kind, concept_id, label, lang, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Versions de l'ontologie (retour arrière possible, BNF15)
CREATE TABLE IF NOT EXISTS chatbot_onto_versions (
  version INT NOT NULL PRIMARY KEY,
  turtle MEDIUMTEXT NOT NULL,
  motif VARCHAR(255) NULL,
  created_at TIMESTAMP NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- État de lecture de chaque URL configurée (BF15)
CREATE TABLE IF NOT EXISTS chatbot_source_status (
  source_id VARCHAR(40) NOT NULL PRIMARY KEY,
  url VARCHAR(500) NOT NULL,
  derniere_lecture TIMESTAMP NULL,
  dernier_succes TIMESTAMP NULL,
  statut VARCHAR(12) NOT NULL DEFAULT 'jamais',   -- ok | echec | jamais
  erreur VARCHAR(500) NULL,
  nb_caracteres INT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Réglages de l'administrateur : moteurs, langues actives (BF/Cas 16)
CREATE TABLE IF NOT EXISTS chatbot_agent_settings (
  cle VARCHAR(60) NOT NULL PRIMARY KEY,
  valeur TEXT NULL,
  updated_at TIMESTAMP NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
