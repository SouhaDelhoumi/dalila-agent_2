<?php

namespace App\Http\Controllers\Carte;

use App\Http\Controllers\Controller;
use App\Services\Dalila\AgentClient;
use Illuminate\Http\Request;

/**
 * Point d'entrée du widget Dalila.
 *
 * ADAPTATION REQUISE : `$legacy` doit pointer vers votre ChatService actuel (j'ai supposé
 * App\Services\ChatService avec une méthode handle(array $payload): array — à ajuster).
 * Le contrôleur n'enlève rien à l'existant : si le service Python est arrêté, lent ou désactivé,
 * l'ancien chemin répond exactement comme avant (BNF4).
 */
class ChatbotAgentController extends Controller
{
    private const LANGS = ['tn', 'fr', 'en', 'ar', 'dz', 'ly', 'de', 'tr'];

    public function __construct(private AgentClient $agent, private \App\Services\ChatService $legacy)
    {
    }

    public function chat(Request $request)
    {
        $data = $request->validate([
            'message'    => 'required|string|max:500',          // F01
            'history'    => 'array|max:20',
            'lang'       => 'nullable|in:' . implode(',', self::LANGS),
            'contexte'   => 'array',
            'session_id' => 'nullable|string|max:64',
        ]);
        $data['session_id'] = $data['session_id'] ?? $request->session()->getId();
        $data['promoteur_id'] = optional($request->user('promoteur'))->id;   // adapter le guard

        if ($this->agent->enabled()) {
            $res = $this->agent->chat($data);
            if ($res) {
                // Fonctions existantes (étude de projet, qualification, rapport PDF) : on les garde.
                if (($res['action']['type'] ?? null) === 'delegate') {
                    return $this->delegate($data, $res);
                }
                return response()->json($res);
            }
        }
        return response()->json($this->legacy->handle($data));       // repli : comportement d'origine
    }

    /** Pivot (Fig. 5 du cahier des charges) : FR -> module existant -> langue du visiteur. */
    private function delegate(array $data, array $res)
    {
        $norm = $this->agent->normalize($data['message'], $data['lang'] ?? null) ?? [];
        $legacy = $this->legacy->handle(array_merge($data, ['message' => $norm['pivot_fr'] ?? $data['message']]));
        $text = $legacy['message'] ?? $legacy['reply'] ?? '';
        $out = $this->agent->rewrite($text, $res['lang'], $res['script']);    // balises/chiffres protégés
        return response()->json(array_merge($legacy, [
            'message' => $out, 'lang' => $res['lang'], 'script' => $res['script'],
            'rtl' => $res['rtl'], 'voice' => $res['voice'], 'log_id' => $res['log_id'],
        ]));
    }

    public function feedback(Request $request)
    {
        $d = $request->validate(['log_id' => 'required|integer', 'utile' => 'required|boolean',
            'commentaire' => 'nullable|string|max:500']);
        return response()->json(['ok' => $this->agent->feedback($d['log_id'], $d['utile'], $d['commentaire'] ?? null)]);
    }

    /** F10 : le fichier audio n'est jamais conservé (BNF8) : lu depuis le tampon temporaire PHP puis oublié. */
    public function stt(Request $request)
    {
        $request->validate(['audio' => 'required|file|max:2048', 'lang' => 'required|in:' . implode(',', self::LANGS)]);
        $f = $request->file('audio');
        $res = $this->agent->stt($f->getRealPath(), $f->getMimeType() ?: 'audio/wav', $request->input('lang'));
        return response()->json($res, isset($res['fallback']) ? 503 : 200);
    }

    public function tts(Request $request)
    {
        $d = $request->validate(['text' => 'required|string|max:4000',
            'lang' => 'required|in:' . implode(',', self::LANGS), 'script' => 'required|in:arab,latn']);
        $res = $this->agent->tts($d['text'], $d['lang'], $d['script']);
        if (isset($res['audio'])) {
            return response($res['audio'], 200, ['Content-Type' => $res['mime'] ?: 'audio/mpeg']);
        }
        return response()->json($res, 503);
    }
}
