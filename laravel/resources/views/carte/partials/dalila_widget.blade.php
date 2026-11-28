{{-- À inclure dans la vue de la carte :  @include('carte.partials.dalila_widget')  --}}
<link rel="stylesheet" href="{{ asset('css/dalila-agent.css') }}">
<div id="dalila-root" role="region" aria-label="Dalila"></div>
<script>
  window.DALILA_CFG = {
    chatUrl: @json(url('/carte/chatbot')),
    feedbackUrl: @json(url('/carte/chatbot/feedback')),
    sttUrl: @json(url('/carte/chatbot/stt')),
    ttsUrl: @json(url('/carte/chatbot/tts')),
    csrf: @json(csrf_token()),
    avatar: @json(asset('images/dalila.png')),
    lang: @json(app()->getLocale()),            // langue de l'interface = indice de départ
    langs: @json(config('dalila.langs')),
    sttMode: 'server'                           // 'browser' : n'utiliser que la reconnaissance du navigateur
  };
  // Contexte envoyé avec chaque question (F03) : adaptez aux variables de votre carte.
  window.DALILA_CONTEXT = function () {
    return { page: location.pathname, zone_id: window.currentZoneId || null, lot_id: window.currentLotId || null,
             favoris: window.favorisIds || [] };
  };
</script>
<script src="{{ asset('js/dalila-agent.js') }}" defer></script>
