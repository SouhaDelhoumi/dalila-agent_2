<?php

use App\Http\Controllers\Admin\AgentAdminController;
use App\Http\Controllers\Carte\ChatbotAgentController;
use Illuminate\Support\Facades\Route;

/*
 * À inclure dans routes/web.php :   require __DIR__.'/dalila.php';
 * Remplace la route POST /carte/chatbot existante (ou la double pendant la transition).
 * `throttle` limite les abus ; adaptez les noms de middleware/guards à votre projet.
 */
Route::prefix('carte/chatbot')->middleware(['web', 'throttle:60,1'])->group(function () {
    Route::post('/', [ChatbotAgentController::class, 'chat']);
    Route::post('/feedback', [ChatbotAgentController::class, 'feedback']);
    Route::post('/stt', [ChatbotAgentController::class, 'stt']);
    Route::post('/tts', [ChatbotAgentController::class, 'tts']);
});

// Back-office : réservé aux administrateurs (adaptez le middleware d'autorisation).
Route::prefix('parametres-carte/agent')->middleware(['web', 'auth', 'can:admin'])->group(function () {
    Route::get('/', [AgentAdminController::class, 'index'])->name('agent.admin');
    Route::any('/proxy/{path}', [AgentAdminController::class, 'proxy'])->where('path', '.*');
});
