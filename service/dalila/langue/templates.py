"""Phrases fixes de Dalila dans les 8 langues et dans l'écriture du visiteur.

Pourquoi des gabarits plutôt que tout confier au moteur d'IA : ils garantissent des
chiffres exacts (BNF1), la même réponse dans les 8 langues (BNF13) et une réponse même si
le moteur d'IA est en panne (BNF4). Le moteur d'IA peut ensuite *améliorer le style*, sous
contrôle (voir agent/guard.py).

⚠ À faire relire par des locuteurs natifs : tn, dz, ly (écriture arabe et arabizi).
Clés absentes pour dz/ly → repli sur l'arabe standard (ar) ou, en arabizi, sur le tunisien.
"""
from __future__ import annotations

from ..config import GOUVERNORATS
from ..semantique.seed import GOUV_LABELS

# T[langue][écriture][clé] ; écriture : 'latn' (latin/arabizi) ou 'arab'
T: dict = {
 "fr": {"latn": {
    "zones_found": "J'ai trouvé {n} zone(s) adaptée(s) dans les données de l'AFI :",
    "zone_line": "{zone} ({gouv}) — {prix}, {nb} lot(s) disponible(s)",
    "price": "{p} DT/m²", "price_na": "prix non communiqué",
    "lot_line": "Lot {num} : {sup} m²", "lots_label": "Lots proposés :",
    "regroup": "Aucun lot ne suffit seul : regroupement de {n} lots ({total} m²), à vérifier avec l'AFI.",
    "total_price": "Prix du terrain (surface demandée × prix unitaire AFI, hors aides) : {total} DT",
    "devreg": "Zone de développement régional : l'aide de l'État est déduite du prix du terrain.",
    "near_line": "{zone} — à {km} km ({com})", "near_header": "Zones les plus proches ({cat}) :",
    "net_line": "{zone} — {cat} : {val}",
    "no_result": "Je n'ai pas trouvé de résultat correspondant dans les données de l'AFI.",
    "contact": "Pour une information précise, contactez l'AFI : {phones} — {email}.",
    "source": "Source : {src}", "ask_service": "Que souhaitez-vous faire exactement ?",
    "service_title": "Service : {nom}", "conds": "Conditions :", "docs": "Pièces requises :", "steps": "Étapes :",
    "fees": "Frais : {x}", "fees_na": "Frais : non précisés dans la source, contactez l'AFI.",
    "deposit": "Lieu de dépôt : {x}", "deposit_na": "Lieu de dépôt : non précisé dans la source, contactez l'AFI.",
    "service_unknown": "Ce service n'est pas dans mes fiches ; je n'invente aucune démarche.",
    "ask_zone_type": "Votre lot se trouve dans quel type de zone ?",
    "advice_intro": "Pour un projet « {secteur} » : organisme(s) à contacter : {orgs}. Équipement utile : {coms}.",
    "advice_why": "Lien : {why}", "ask_precision": "Pouvez-vous préciser votre besoin (lieu, surface, secteur) ?",
    "cheapest_note": "Classement du moins cher au plus cher (prix unitaire AFI).",
    "voice_dialect_note": "Voix en arabe standard (pas de voix adaptée à ce dialecte).",
    "help_menu": "Je peux chercher un lot, comparer des zones, ou vous guider vers un service de l'AFI.",
 }},
 "en": {"latn": {
    "zones_found": "I found {n} suitable zone(s) in AFI data:",
    "zone_line": "{zone} ({gouv}) — {prix}, {nb} lot(s) available",
    "price": "{p} DT/m²", "price_na": "price not disclosed",
    "lot_line": "Lot {num}: {sup} m²", "lots_label": "Suggested lots:",
    "regroup": "No single lot is large enough: combination of {n} lots ({total} m²), to be checked with AFI.",
    "total_price": "Land price (requested area × AFI unit price, before incentives): {total} DT",
    "devreg": "Regional development zone: the State aid is deducted from the land price.",
    "near_line": "{zone} — {km} km away ({com})", "near_header": "Closest zones ({cat}):",
    "net_line": "{zone} — {cat}: {val}",
    "no_result": "I did not find a matching result in AFI data.",
    "contact": "For precise information, contact AFI: {phones} — {email}.",
    "source": "Source: {src}", "ask_service": "What exactly would you like to do?",
    "service_title": "Service: {nom}", "conds": "Conditions:", "docs": "Required documents:", "steps": "Steps:",
    "fees": "Fees: {x}", "fees_na": "Fees: not stated in the source, please contact AFI.",
    "deposit": "Where to apply: {x}", "deposit_na": "Where to apply: not stated in the source, please contact AFI.",
    "service_unknown": "This service is not in my records; I do not invent procedures.",
    "ask_zone_type": "In which type of zone is your lot located?",
    "advice_intro": "For a “{secteur}” project: organisation(s) to contact: {orgs}. Useful facility: {coms}.",
    "advice_why": "Link: {why}", "ask_precision": "Could you specify your need (place, area, sector)?",
    "cheapest_note": "Sorted from cheapest to most expensive (AFI unit price).",
    "voice_dialect_note": "Voice in standard Arabic (no voice available for this dialect).",
    "help_menu": "I can look for a lot, compare zones, or guide you to an AFI service.",
 }},
 "de": {"latn": {
    "zones_found": "Ich habe {n} passende Zone(n) in den AFI-Daten gefunden:",
    "zone_line": "{zone} ({gouv}) — {prix}, {nb} Grundstück(e) verfügbar",
    "price": "{p} DT/m²", "price_na": "Preis nicht veröffentlicht",
    "lot_line": "Los {num}: {sup} m²", "lots_label": "Vorgeschlagene Grundstücke:",
    "regroup": "Kein einzelnes Grundstück genügt: Zusammenlegung von {n} Losen ({total} m²), mit der AFI zu prüfen.",
    "total_price": "Grundstückspreis (gewünschte Fläche × AFI-Einheitspreis, ohne Förderung): {total} DT",
    "devreg": "Regionale Entwicklungszone: die staatliche Beihilfe wird vom Grundstückspreis abgezogen.",
    "near_line": "{zone} — {km} km entfernt ({com})", "near_header": "Nächstgelegene Zonen ({cat}):",
    "net_line": "{zone} — {cat}: {val}",
    "no_result": "In den AFI-Daten habe ich kein passendes Ergebnis gefunden.",
    "contact": "Für genaue Auskünfte wenden Sie sich an die AFI: {phones} — {email}.",
    "source": "Quelle: {src}", "ask_service": "Was möchten Sie genau tun?",
    "service_title": "Dienstleistung: {nom}", "conds": "Bedingungen:", "docs": "Erforderliche Unterlagen:", "steps": "Schritte:",
    "fees": "Gebühren: {x}", "fees_na": "Gebühren: in der Quelle nicht angegeben, bitte die AFI kontaktieren.",
    "deposit": "Einreichungsort: {x}", "deposit_na": "Einreichungsort: in der Quelle nicht angegeben, bitte die AFI kontaktieren.",
    "service_unknown": "Diese Dienstleistung ist nicht in meinen Unterlagen; ich erfinde keine Verfahren.",
    "ask_zone_type": "In welcher Art von Zone liegt Ihr Grundstück?",
    "advice_intro": "Für ein Projekt „{secteur}“: zuständige Stelle(n): {orgs}. Nützliche Infrastruktur: {coms}.",
    "advice_why": "Zusammenhang: {why}", "ask_precision": "Können Sie Ihren Bedarf präzisieren (Ort, Fläche, Branche)?",
    "cheapest_note": "Sortiert vom günstigsten zum teuersten (AFI-Einheitspreis).",
    "voice_dialect_note": "Stimme auf Standardarabisch (keine passende Dialektstimme).",
    "help_menu": "Ich kann ein Grundstück suchen, Zonen vergleichen oder Sie zu einem AFI-Dienst führen.",
 }},
 "tr": {"latn": {
    "zones_found": "AFI verilerinde {n} uygun bölge buldum:",
    "zone_line": "{zone} ({gouv}) — {prix}, {nb} müsait parsel",
    "price": "{p} DT/m²", "price_na": "fiyat açıklanmadı",
    "lot_line": "Parsel {num}: {sup} m²", "lots_label": "Önerilen parseller:",
    "regroup": "Tek parsel yetmiyor: {n} parselin birleşimi ({total} m²), AFI ile doğrulanmalı.",
    "total_price": "Arsa bedeli (istenen alan × AFI birim fiyatı, teşvikler hariç): {total} DT",
    "devreg": "Bölgesel kalkınma bölgesi: devlet yardımı arsa bedelinden düşülür.",
    "near_line": "{zone} — {km} km uzaklıkta ({com})", "near_header": "En yakın bölgeler ({cat}):",
    "net_line": "{zone} — {cat}: {val}",
    "no_result": "AFI verilerinde uygun bir sonuç bulamadım.",
    "contact": "Kesin bilgi için AFI ile iletişime geçin: {phones} — {email}.",
    "source": "Kaynak: {src}", "ask_service": "Tam olarak ne yapmak istiyorsunuz?",
    "service_title": "Hizmet: {nom}", "conds": "Koşullar:", "docs": "Gerekli belgeler:", "steps": "Adımlar:",
    "fees": "Ücret: {x}", "fees_na": "Ücret: kaynakta belirtilmemiş, lütfen AFI ile iletişime geçin.",
    "deposit": "Başvuru yeri: {x}", "deposit_na": "Başvuru yeri: kaynakta belirtilmemiş, lütfen AFI ile iletişime geçin.",
    "service_unknown": "Bu hizmet kayıtlarımda yok; usul uydurmam.",
    "ask_zone_type": "Parseliniz hangi tür bölgede?",
    "advice_intro": "“{secteur}” projesi için: başvurulacak kurum(lar): {orgs}. Faydalı altyapı: {coms}.",
    "advice_why": "Bağlantı: {why}", "ask_precision": "İhtiyacınızı belirtir misiniz (yer, alan, sektör)?",
    "cheapest_note": "En ucuzdan pahalıya sıralı (AFI birim fiyatı).",
    "voice_dialect_note": "Standart Arapça ses (bu lehçe için uygun ses yok).",
    "help_menu": "Parsel arayabilir, bölgeleri karşılaştırabilir veya sizi bir AFI hizmetine yönlendirebilirim.",
 }},
 "ar": {"arab": {
    "zones_found": "وجدت {n} منطقة مناسبة في بيانات الوكالة:",
    "zone_line": "{zone} ({gouv}) — {prix}، {nb} قطعة متاحة",
    "price": "{p} د.ت/م²", "price_na": "السعر غير معلن",
    "lot_line": "القطعة {num}: {sup} م²", "lots_label": "القطع المقترحة:",
    "regroup": "لا توجد قطعة واحدة كافية: تجميع {n} قطع ({total} م²)، يجب التثبت منه لدى الوكالة.",
    "total_price": "ثمن الأرض (المساحة المطلوبة × سعر الوكالة للمتر المربع، دون احتساب الحوافز): {total} د.ت",
    "devreg": "منطقة تنمية جهوية: تُخصم مساعدة الدولة من ثمن الأرض.",
    "near_line": "{zone} — على بعد {km} كم ({com})", "near_header": "أقرب المناطق ({cat}):",
    "net_line": "{zone} — {cat}: {val}",
    "no_result": "لم أجد نتيجة مطابقة في بيانات الوكالة.",
    "contact": "للحصول على معلومة دقيقة، اتصلوا بالوكالة: {phones} — {email}.",
    "source": "المصدر: {src}", "ask_service": "ماذا تريد أن تفعل بالضبط؟",
    "service_title": "الخدمة: {nom}", "conds": "الشروط:", "docs": "الوثائق المطلوبة:", "steps": "المراحل:",
    "fees": "المعاليم: {x}", "fees_na": "المعاليم: غير مذكورة في المصدر، يرجى الاتصال بالوكالة.",
    "deposit": "مكان إيداع الطلب: {x}", "deposit_na": "مكان إيداع الطلب: غير مذكور في المصدر، يرجى الاتصال بالوكالة.",
    "service_unknown": "هذه الخدمة غير موجودة في بطاقاتي؛ لا أختلق أي إجراء.",
    "ask_zone_type": "في أي نوع من المناطق توجد قطعتك؟",
    "advice_intro": "لمشروع «{secteur}»: الجهة المعنية: {orgs}. التجهيز المفيد: {coms}.",
    "advice_why": "الصلة: {why}", "ask_precision": "هل يمكنك توضيح حاجتك (المكان، المساحة، القطاع)؟",
    "cheapest_note": "الترتيب من الأرخص إلى الأغلى (سعر الوكالة للمتر المربع).",
    "voice_dialect_note": "قراءة بالعربية الفصحى.",
    "help_menu": "يمكنني البحث عن قطعة أرض، ومقارنة المناطق، أو توجيهك إلى خدمة من خدمات الوكالة.",
 }},
}
# tunisien : arabe + arabizi ------------------------------------------------------------
T["tn"] = {"arab": {
    "zones_found": "لقيت {n} منطقة مناسبة في معطيات الوكالة:",
    "zone_line": "{zone} ({gouv}) — {prix}، {nb} قطعة متوفرة",
    "price": "{p} د.ت للمتر المربع", "price_na": "السوم موش معلن",
    "lot_line": "القطعة {num}: {sup} م²", "lots_label": "القطع المقترحة:",
    "regroup": "ما فماش قطعة وحدها تكفي: تجميع {n} قطع ({total} م²)، لازم تتثبت منو عند الوكالة.",
    "total_price": "ثمن الأرض (المساحة اللي طلبتها × سوم الوكالة للمتر المربع، من غير الحوافز): {total} د.ت",
    "devreg": "منطقة تنمية جهوية: مساعدة الدولة تتنقص من ثمن الأرض.",
    "near_line": "{zone} — بعيدة {km} كم ({com})", "near_header": "أقرب المناطق ({cat}):",
    "net_line": "{zone} — {cat}: {val}",
    "no_result": "ما لقيتش نتيجة تطابق في معطيات الوكالة.",
    "contact": "باش تاخو معلومة دقيقة، اتصلو بالوكالة: {phones} — {email}.",
    "source": "المصدر: {src}", "ask_service": "شنية اللي تحب تعملو بالضبط؟",
    "service_title": "الخدمة: {nom}", "conds": "الشروط:", "docs": "الوثائق المطلوبة:", "steps": "المراحل:",
    "fees": "المعلوم: {x}", "fees_na": "المعلوم: موش مذكور في المصدر، اتصل بالوكالة.",
    "deposit": "وين تعمل الطلب: {x}", "deposit_na": "وين تعمل الطلب: موش مذكور في المصدر، اتصل بالوكالة.",
    "service_unknown": "الخدمة هاذي موش في بطاقاتي؛ ما نخترعش إجراءات.",
    "ask_zone_type": "القطعة متاعك في أنهي نوع منطقة؟",
    "advice_intro": "لمشروع «{secteur}»: الجهة اللي تتصل بيها: {orgs}. التجهيز المفيد: {coms}.",
    "advice_why": "العلاقة: {why}", "ask_precision": "تنجم توضحلي أكثر (البلاصة، المساحة، القطاع)؟",
    "cheapest_note": "الترتيب من الأرخص للأغلى (سوم الوكالة).",
    "voice_dialect_note": "القراءة بالعربية الفصحى.",
    "help_menu": "نجم نلوجلك على قطعة أرض، نقارن المناطق، ولا نوجهك لخدمة من خدمات الوكالة.",
}, "latn": {
    "zones_found": "L9it {n} man6a9a mnasba fi m3tayat el wikala:",
    "zone_line": "{zone} ({gouv}) — {prix}, {nb} 9it3a mawjouda",
    "price": "{p} DT lel metr marba3", "price_na": "s3ar mouch m3alen",
    "lot_line": "9it3a {num}: {sup} m²", "lots_label": "El 9ta3 el mou9tara7a:",
    "regroup": "Ma famech 9it3a w7edha tekfi: tajmi3 {n} 9ta3 ({total} m²), lazem tet2aked menha 3and el wikala.",
    "total_price": "Thaman el ard (el mosa7a elli 6lebtha × s3ar el wikala, bidoun 7awafez): {total} DT",
    "devreg": "Man6a9a tanmia jihawia: mosa3dit el dawla tetna99es men thaman el ard.",
    "near_line": "{zone} — b3ida {km} km ({com})", "near_header": "A9rab el man6a9a ({cat}):",
    "net_line": "{zone} — {cat}: {val}",
    "no_result": "Ma l9itech natija tou6abek fi m3tayat el wikala.",
    "contact": "Bech ta5ou ma3louma da9i9a, ittasslou bel wikala: {phones} — {email}.",
    "source": "El masdar: {src}", "ask_service": "Chnowa elli ti7eb t3amlou bel dhabt?",
    "service_title": "El khidma: {nom}", "conds": "Echorout:", "docs": "El wtha2e9 el matlouba:", "steps": "El mara7el:",
    "fees": "El ma3loum: {x}", "fees_na": "El ma3loum: mouch madhkour fel masdar, ittasel bel wikala.",
    "deposit": "Win ta3mel el talab: {x}", "deposit_na": "Win ta3mel el talab: mouch madhkour fel masdar, ittasel bel wikala.",
    "service_unknown": "El khidma hedhi mouch fi bita9ati; ma nokhtare3ch ijra2at.",
    "ask_zone_type": "El 9it3a mte3ek fi anhi no3 man6a9a?",
    "advice_intro": "Li machrou3 «{secteur}»: el jiha elli tittasel biha: {orgs}. El tajhiz el mofid: {coms}.",
    "advice_why": "El 3ala9a: {why}", "ask_precision": "Tnajem twadhe7li akther (el blasa, el mosa7a, el 9ita3)?",
    "cheapest_note": "Tartib men el arkhas lel aghla (s3ar el wikala).",
    "voice_dialect_note": "El 9ra2a bel 3arabiya el fos7a.",
    "help_menu": "Nnajem nlawejlek 3la 9it3a ard, n9aren el man6a9a, wala nwajhek l khidma men khadamat el wikala.",
}}
# algérien et libyen : phrases essentielles (le reste se replie sur l'arabe standard) -----
T["dz"] = {"arab": {
    "zones_found": "لقيت {n} منطقة مناسبة في معطيات الوكالة:",
    "zone_line": "{zone} ({gouv}) — {prix}، {nb} قطعة متوفرة",
    "price": "{p} د.ت للمتر المربع", "price_na": "السعر ما هوش معلن",
    "no_result": "ما لقيتش نتيجة تناسبك في معطيات الوكالة.",
    "contact": "للمعلومة الدقيقة، اتصل بالوكالة: {phones} — {email}.",
    "devreg": "منطقة تنمية جهوية: مساعدة الدولة تتخصم من ثمن الأرض.",
}, "latn": {
    "zones_found": "L9it {n} mantiqa mounasba fi m3loumat el wakala:",
    "zone_line": "{zone} ({gouv}) — {prix}, {nb} 9it3a disponible",
    "price": "{p} DT lel metr carré", "price_na": "le prix ma houch m3alan",
    "no_result": "Ma l9itch natija tnasbek fi m3loumat el wakala.",
    "contact": "Lel m3louma ed9i9a, ittasel bel wakala: {phones} — {email}.",
    "devreg": "Mantiqa tanmia jihawia: mosa3dat edawla tet5ased men thaman el ard.",
}}
T["ly"] = {"arab": {
    "zones_found": "لقيت {n} منطقة مناسبة في بيانات الوكالة:",
    "zone_line": "{zone} ({gouv}) — {prix}، {nb} قطعة متاحة",
    "price": "{p} د.ت للمتر المربع", "price_na": "السعر مش معلن",
    "no_result": "ما لقيتش نتيجة مناسبة في بيانات الوكالة.",
    "contact": "للمعلومة الدقيقة، اتصل بالوكالة: {phones} — {email}.",
    "devreg": "منطقة تنمية جهوية: مساعدة الدولة تنخصم من ثمن الأرض.",
}, "latn": {
    "zones_found": "L9it {n} mantiqa monasba fi bayanat el wakala:",
    "zone_line": "{zone} ({gouv}) — {prix}, {nb} 9it3a mawjouda",
    "price": "{p} DT lel metr morabba3", "price_na": "el s3ar mish m3alan",
    "no_result": "Ma l9itesh natija monasba fi bayanat el wakala.",
    "contact": "Lel ma3louma ed9i9a, ittasel bel wakala: {phones} — {email}.",
    "devreg": "Mantiqa tanmia jihawia: mosa3dat el dawla tenkhasam men thaman el ard.",
}}

# Noms d'affichage des services (BF22). Dialectes : écriture arabe → libellés `ar` ; arabizi → français
# (c'est ainsi que les démarches administratives sont nommées à l'oral en Tunisie).
SERVICES = {
    "srv_acquisition": {"fr": "Acquisition d'un lot", "en": "Lot acquisition", "ar": "اقتناء قطعة أرض صناعية", "de": "Erwerb eines Grundstücks", "tr": "Sanayi arsası edinme"},
    "srv_enchere": {"fr": "Vente aux enchères publiques", "en": "Public auction", "ar": "البيع بالمزاد العلني", "de": "Öffentliche Versteigerung", "tr": "Açık artırma"},
    "srv_situation_fonciere": {"fr": "Attestation de situation foncière", "en": "Land status certificate", "ar": "شهادة الوضعية العقارية", "de": "Bescheinigung der Grundstückssituation", "tr": "Arazi durum belgesi"},
    "srv_hypotheque": {"fr": "Attestation d'insertion d'hypothèque", "en": "Mortgage insertion certificate", "ar": "شهادة إدراج رهن", "de": "Hypothekenbescheinigung", "tr": "İpotek şerhi belgesi"},
    "srv_mainlevee": {"fr": "Attestation de mainlevée", "en": "Release certificate (mainlevée)", "ar": "شهادة رفع اليد", "de": "Freigabebescheinigung", "tr": "Fek belgesi"},
    "srv_acte_precision": {"fr": "Acte de précision ou contrat final", "en": "Clarification deed or final contract", "ar": "عقد التوضيح أو العقد النهائي", "de": "Klarstellungsurkunde oder Endvertrag", "tr": "Tespit belgesi veya kesin sözleşme"},
    "srv_autorisation_vente": {"fr": "Autorisation de vente (leasing)", "en": "Sale authorization (leasing)", "ar": "ترخيص البيع (ليزينغ)", "de": "Verkaufsgenehmigung (Leasing)", "tr": "Satış izni (leasing)"},
    "srv_copie_conforme": {"fr": "Copie conforme", "en": "Certified copy", "ar": "نسخة مطابقة للأصل", "de": "Beglaubigte Kopie", "tr": "Onaylı suret"},
}
VARIANTS = {   # acquisition : deux régimes (fiches 12-14 et 15-17)
    "devreg": {"fr": "Zone de développement régional", "en": "Regional development zone", "ar": "منطقة تنمية جهوية", "de": "Regionale Entwicklungszone", "tr": "Bölgesel kalkınma bölgesi"},
    "littoral": {"fr": "Zones littorales / Grand Tunis", "en": "Coastal zones / Greater Tunis", "ar": "المناطق الساحلية / تونس الكبرى", "de": "Küstenzonen / Groß-Tunis", "tr": "Kıyı bölgeleri / Büyük Tunus"},
}
SECTEURS = {"peche": {"fr": "pêche", "en": "fishing", "ar": "الصيد البحري", "de": "Fischerei", "tr": "balıkçılık"},
            "agroalimentaire": {"fr": "agroalimentaire", "en": "food processing", "ar": "الصناعات الغذائية", "de": "Lebensmittelindustrie", "tr": "gıda sanayi"},
            "textile": {"fr": "textile", "en": "textile", "ar": "النسيج", "de": "Textil", "tr": "tekstil"},
            "bois": {"fr": "bois", "en": "wood", "ar": "الخشب", "de": "Holz", "tr": "ahşap"},
            "chimie": {"fr": "chimie", "en": "chemicals", "ar": "الكيمياء", "de": "Chemie", "tr": "kimya"},
            "mecanique_electrique": {"fr": "mécanique et électrique", "en": "mechanical and electrical", "ar": "الميكانيك والكهرباء", "de": "Maschinenbau/Elektro", "tr": "makine ve elektrik"},
            "materiaux_construction": {"fr": "matériaux de construction", "en": "construction materials", "ar": "مواد البناء", "de": "Baustoffe", "tr": "inşaat malzemeleri"}}
COMMODITE_NOMS = {"port": {"fr": "port", "en": "port", "ar": "ميناء", "de": "Hafen", "tr": "liman"},
                  "aeroport": {"fr": "aéroport", "en": "airport", "ar": "مطار", "de": "Flughafen", "tr": "havalimanı"},
                  "gare": {"fr": "gare", "en": "station", "ar": "محطة قطار", "de": "Bahnhof", "tr": "tren istasyonu"},
                  "autoroute": {"fr": "autoroute", "en": "motorway", "ar": "طريق سيارة", "de": "Autobahn", "tr": "otoyol"},
                  "electricite": {"fr": "électricité", "en": "electricity", "ar": "كهرباء", "de": "Strom", "tr": "elektrik"},
                  "eau": {"fr": "eau", "en": "water", "ar": "ماء", "de": "Wasser", "tr": "su"},
                  "gaz": {"fr": "gaz", "en": "gas", "ar": "غاز", "de": "Gas", "tr": "gaz"},
                  "telecom": {"fr": "télécom", "en": "telecom", "ar": "اتصالات", "de": "Telekom", "tr": "telekom"},
                  "assainissement": {"fr": "assainissement", "en": "sanitation", "ar": "تطهير", "de": "Abwasser", "tr": "kanalizasyon"},
                  "telephone": {"fr": "téléphone", "en": "phone", "ar": "هاتف", "de": "Telefon", "tr": "telefon"}}
ORGANISMES = {"apia": "APIA", "apii": "APII", "tia": "TIA", "fipa": "FIPA", "afi": "AFI", "ins": "INS"}


def _fallback(lang: str, script: str) -> list[tuple[str, str]]:
    chain = [(lang, script)]
    if lang in ("dz", "ly"):
        chain.append(("tn", script))              # dialecte maghrébin voisin
    if script == "arab":
        chain.append(("ar", "arab"))
    else:
        chain.append(("fr", "latn"))
    return chain


def t(key: str, lang: str, script: str, **kw) -> str:
    """Phrase `key` dans (langue, écriture) avec repli ; `{x}` remplacés par kw."""
    if lang in ("fr", "en", "de", "tr"):
        script = "latn"
    elif lang == "ar":
        script = "arab"
    for l, s in _fallback(lang, script):
        txt = T.get(l, {}).get(s, {}).get(key)
        if txt is not None:
            return txt.format(**kw) if kw else txt
    raise KeyError(key)


def pick(table: dict, key: str, lang: str, script: str) -> str:
    """Nom d'affichage dans la langue (services, secteurs…), avec les replis dialecte décrits plus haut."""
    d = table.get(key, {})
    if lang in d:
        return d[lang]
    if script == "arab" and "ar" in d:
        return d["ar"]
    return d.get("fr", key)


def fmt_num(x) -> str:
    if x is None:
        return ""
    if isinstance(x, float) and x.is_integer():
        x = int(x)
    return str(x) if not isinstance(x, float) else ("%.2f" % x).rstrip("0").rstrip(".")


def gouv_name(gid: int | None, lang: str, script: str) -> str:
    fr = GOUVERNORATS.get(gid or 0, "")
    ar, latn = GOUV_LABELS.get(gid or 0, ([], []))
    if script == "arab" and ar:
        return ar[0]
    return fr


# --- rubriques complémentaires -------------------------------------------------------------
_EXTRA = {
    ("fr", "latn"): {"fr_note": "", "prefill": "J'ai pré-rempli votre demande d'acquisition (zone {zone}, lot {lot}). Vérifiez-la : elle ne sera déposée qu'après votre confirmation.", "ask_lot_ctx": "Ouvrez d'abord un lot sur la carte pour que je prépare la demande."},
    ("en", "latn"): {"fr_note": "Official content (in French):", "prefill": "I pre-filled your acquisition request (zone {zone}, lot {lot}). Please review it: it is only submitted after you confirm.", "ask_lot_ctx": "Open a lot on the map first so I can prepare the request."},
    ("de", "latn"): {"fr_note": "Offizieller Inhalt (auf Französisch):", "prefill": "Ich habe Ihren Erwerbsantrag vorausgefüllt (Zone {zone}, Los {lot}). Bitte prüfen: Er wird erst nach Ihrer Bestätigung eingereicht.", "ask_lot_ctx": "Öffnen Sie zuerst ein Grundstück auf der Karte."},
    ("tr", "latn"): {"fr_note": "Resmî içerik (Fransızca):", "prefill": "Edinme talebinizi önceden doldurdum (bölge {zone}, parsel {lot}). Lütfen kontrol edin: onayınızdan sonra gönderilir.", "ask_lot_ctx": "Önce haritada bir parsel açın."},
    ("ar", "arab"): {"fr_note": "المحتوى الرسمي (بالفرنسية):", "prefill": "ملأت مسبقا مطلب الاقتناء (المنطقة {zone}، القطعة {lot}). راجعه: لن يُودع إلا بعد تأكيدك.", "ask_lot_ctx": "افتح قطعة على الخريطة أولا لأحضّر الطلب."},
    ("tn", "arab"): {"fr_note": "المحتوى الرسمي (بالفرنسية):", "prefill": "عمرتلك مسبقا مطلب الاقتناء (المنطقة {zone}، القطعة {lot}). راجعو: ما يتبعثش كان بعد ما تأكدو.", "ask_lot_ctx": "حل قطعة على الخريطة قبل باش نحضرلك الطلب."},
    ("tn", "latn"): {"fr_note": "El mo7tawa el rasmi (bel fransawi):", "prefill": "3ammartlek mousabba9an talab el i9tina2 (man6a9a {zone}, 9it3a {lot}). Raje3ou: ma yetb3athch ken ba3d ma tet2aked.", "ask_lot_ctx": "7el 9it3a 3al khrita 9bal bech n7adherlek el talab."},
}
for (_l, _s), _d in _EXTRA.items():
    T[_l][_s].update(_d)
