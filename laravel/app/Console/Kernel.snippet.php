<?php
// À COPIER dans la méthode schedule() de app/Console/Kernel.php (tâches automatiques de Dalila).

use Illuminate\Support\Facades\Http;

$schedule->call(function () {   // chaque dimanche à 03:00 : relire les sources officielles (BF15)
    Http::withHeaders(['X-Admin-Token' => config('dalila.admin_token')])
        ->timeout(600)->post(config('dalila.url') . '/admin/sources/refresh');
})->weeklyOn(0, '03:00')->name('dalila-sources')->onOneServer();

$schedule->call(function () {   // chaque nuit à 02:00 : apprentissage contrôlé (BF18)
    Http::withHeaders(['X-Admin-Token' => config('dalila.admin_token')])
        ->timeout(300)->post(config('dalila.url') . '/admin/learning/run');
})->dailyAt('02:00')->name('dalila-learning')->onOneServer();
