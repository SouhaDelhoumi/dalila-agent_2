<?php

/**
 * Configuration de l'intégration Dalila (agent Python) dans le projet Laravel de l'AFI.
 * Toutes les valeurs viennent du .env : rien de secret dans le dépôt (BNF9).
 */
return [
    // Active l'agent. false => Laravel utilise uniquement l'ancien ChatService (retour arrière instantané).
    'enabled' => env('DALILA_AGENT_ENABLED', true),

    // URL interne du service Python (jamais exposée au navigateur).
    'url' => env('DALILA_AGENT_URL', 'http://127.0.0.1:8010'),

    // Secrets partagés avec le service (SERVICE_TOKEN / ADMIN_TOKEN de service/.env).
    'service_token' => env('DALILA_SERVICE_TOKEN'),
    'admin_token'   => env('DALILA_ADMIN_TOKEN'),

    // BNF2 : réponse texte < 35 s. Au-delà, on bascule sur l'ancien module.
    'timeout' => (int) env('DALILA_TIMEOUT', 30),

    // Langues proposées dans le widget (l'administrateur peut aussi les restreindre côté service).
    'langs' => ['tn', 'fr', 'en', 'ar', 'dz', 'ly', 'de', 'tr'],
];
