<?php

namespace App\Http\Controllers\Admin;

use App\Http\Controllers\Controller;
use App\Services\Dalila\AgentClient;
use Illuminate\Http\Request;

/**
 * Back-office « Paramètres carte → Agent » : le navigateur de l'administrateur parle à Laravel,
 * Laravel parle au service Python avec le jeton d'administration (jamais exposé au navigateur).
 */
class AgentAdminController extends Controller
{
    private const ALLOWED = ['unanswered', 'needs', 'learning/run', 'learning/journal', 'evaluation', 'sources',
        'sources/refresh', 'ontology/check', 'settings'];

    public function __construct(private AgentClient $agent)
    {
    }

    public function index()
    {
        return view('parametres_carte.agent');
    }

    public function proxy(Request $request, string $path)
    {
        $ok = in_array($path, self::ALLOWED, true)
            || preg_match('#^(learning/\d+/rollback|sources/\d+)$#', $path);
        abort_unless($ok, 404);
        $r = $this->agent->admin($request->method(), '/' . $path, $request->all());
        return response()->json($r['body'], $r['status']);
    }
}
