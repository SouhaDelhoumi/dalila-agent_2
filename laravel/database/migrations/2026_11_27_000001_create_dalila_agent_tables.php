<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

/** Miroir Laravel de service/sql/001_dalila_agent.sql (utiliser l'un OU l'autre, pas les deux). */
return new class extends Migration {
    public function up(): void
    {
        Schema::create('chatbot_agent_meta', function (Blueprint $t) {
            $t->id();
            $t->unsignedBigInteger('log_id')->index();
            $t->string('script', 8);
            $t->decimal('confidence', 3, 2)->default(0);
            $t->boolean('comprise')->default(true);
            $t->text('flags')->nullable();
            $t->timestamp('created_at')->nullable();
        });
        Schema::create('chatbot_onto_additions', function (Blueprint $t) {
            $t->id();
            $t->string('kind', 16);
            $t->string('concept_id', 80);
            $t->string('label');
            $t->string('lang', 12)->default('tn_latn');
            $t->string('famille', 20)->nullable();
            $t->string('origine');
            $t->unsignedInteger('nb_sessions')->default(0);
            $t->text('controle')->nullable();
            $t->string('status', 10)->default('publie')->index();
            $t->unsignedInteger('version_publiee')->nullable();
            $t->string('annule_par', 80)->nullable();
            $t->timestamps();
            $t->unique(['kind', 'concept_id', 'label', 'lang', 'status'], 'uq_add');
        });
        Schema::create('chatbot_onto_versions', function (Blueprint $t) {
            $t->unsignedInteger('version')->primary();
            $t->mediumText('turtle');
            $t->string('motif')->nullable();
            $t->timestamp('created_at')->nullable();
        });
        Schema::create('chatbot_source_status', function (Blueprint $t) {
            $t->string('source_id', 40)->primary();
            $t->string('url', 500);
            $t->timestamp('derniere_lecture')->nullable();
            $t->timestamp('dernier_succes')->nullable();
            $t->string('statut', 12)->default('jamais');
            $t->string('erreur', 500)->nullable();
            $t->unsignedInteger('nb_caracteres')->nullable();
        });
        Schema::create('chatbot_agent_settings', function (Blueprint $t) {
            $t->string('cle', 60)->primary();
            $t->text('valeur')->nullable();
            $t->timestamp('updated_at')->nullable();
        });
    }

    public function down(): void
    {
        foreach (['chatbot_agent_settings', 'chatbot_source_status', 'chatbot_onto_versions',
                     'chatbot_onto_additions', 'chatbot_agent_meta'] as $t) {
            Schema::dropIfExists($t);
        }
    }
};
