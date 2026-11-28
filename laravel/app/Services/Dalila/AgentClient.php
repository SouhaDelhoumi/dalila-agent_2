<?php

namespace App\Services\Dalila;

use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Log;

/**
 * Client HTTP du service Python « Dalila ».
 * Règle : toute erreur renvoie null — l'appelant retombe alors sur l'ancien ChatService (BNF4).
 */
class AgentClient
{
    private function http(string $who, ?int $timeout = null)
    {
        return Http::baseUrl(config('dalila.url'))
            ->withHeaders($who === 'admin'
                ? ['X-Admin-Token' => config('dalila.admin_token')]
                : ['X-Service-Token' => config('dalila.service_token')])
            ->timeout($timeout ?? config('dalila.timeout'))
            ->acceptJson();
    }

    public function enabled(): bool
    {
        return (bool) config('dalila.enabled') && config('dalila.service_token');
    }

    /** Question du visiteur -> réponse structurée ; null si le service est indisponible. */
    public function chat(array $payload): ?array
    {
        try {
            $r = $this->http('service')->post('/chat', $payload);
            return $r->successful() ? $r->json() : null;
        } catch (\Throwable $e) {
            Log::warning('Dalila agent indisponible : ' . $e->getMessage());
            return null;
        }
    }

    /** Pour les modules existants : langue détectée + message pivot en français. */
    public function normalize(string $message, ?string $lang = null): ?array
    {
        try {
            $r = $this->http('service', 10)->post('/normalize', ['message' => $message, 'lang' => $lang]);
            return $r->successful() ? $r->json() : null;
        } catch (\Throwable $e) {
            return null;
        }
    }

    /** Réponse française d'un module existant -> langue/écriture du visiteur (chiffres protégés). */
    public function rewrite(string $text, string $lang, string $script): string
    {
        if ($lang === 'fr') {
            return $text;
        }
        try {
            $r = $this->http('service', 20)->post('/rewrite', compact('text', 'lang', 'script'));
            return $r->successful() ? ($r->json('text') ?? $text) : $text;
        } catch (\Throwable $e) {
            return $text;
        }
    }

    public function feedback(int $logId, bool $utile, ?string $commentaire): bool
    {
        try {
            return $this->http('service', 10)->post('/feedback', [
                'log_id' => $logId, 'utile' => $utile, 'commentaire' => $commentaire,
            ])->successful();
        } catch (\Throwable $e) {
            return false;
        }
    }

    /** Audio -> texte. Renvoie ['text' => ..] ou ['fallback' => 'browser'] (le navigateur prend le relais). */
    public function stt(string $audioPath, string $mime, string $lang): array
    {
        try {
            $r = $this->http('service', 25)
                ->attach('audio', file_get_contents($audioPath), 'voice', ['Content-Type' => $mime])
                ->post('/stt', ['lang' => $lang]);
            return $r->successful() ? $r->json() : ['fallback' => 'browser'];
        } catch (\Throwable $e) {
            return ['fallback' => 'browser'];
        }
    }

    /** Texte -> audio. Retourne ['audio' => binaire, 'mime' => ..] ou ['fallback' => .., 'text' => .., 'voice' => ..]. */
    public function tts(string $text, string $lang, string $script): array
    {
        try {
            $r = $this->http('service', 25)->post('/tts', compact('text', 'lang', 'script'));
            if ($r->successful()) {
                return ['audio' => $r->body(), 'mime' => $r->header('Content-Type')];
            }
            return $r->json() ?: ['fallback' => 'browser'];
        } catch (\Throwable $e) {
            return ['fallback' => 'browser'];
        }
    }

    /** Appels d'administration (back-office). */
    public function admin(string $method, string $path, array $data = []): array
    {
        $r = $this->http('admin')->send(strtoupper($method), '/admin' . $path,
            strtoupper($method) === 'GET' ? ['query' => $data] : ['json' => $data]);
        return ['status' => $r->status(), 'body' => $r->json() ?? $r->body()];
    }
}
