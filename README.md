# MAYG-ASSISTANCE

MAYG ni msaidizi wa SMS unaoendeshwa kwenye Android kupitia Termux. Termux ndiyo inayosoma na kutuma SMS; Cloudflare Worker/D1 huunganisha kifaa na PWA Dashboard. Hakuna Android APK inayohitajika.

## Mahitaji
- Android yenye SIM na ruhusa za SMS.
- Termux pamoja na Termux:API.
- Python na Git ndani ya Termux.
- API key ya provider inaweza kuongezwa baadaye kupitia Admin Dashboard; si lazima iwepo kabla ya kuanza MAYG.
- MAYG SMS Bridge Worker, D1 na PWA zikiwa deployed Cloudflare.

## Kusakinisha / kusasisha kwenye Termux

~~~bash
pkg update
pkg install python git termux-api
cd ~/MAYG-ASSISTANCE
git pull origin main
python -m pip install -r requirements.txt
python -m compileall -q mayg main.py
python -m unittest discover -s tests -v
bash run.sh
~~~

## Usanidi wa mara ya kwanza

Setup Wizard huuliza:
1. Namba ya mmiliki kwa muundo wa kimataifa, mfano +2557XXXXXXXX.
2. Hiari: Legacy API Base URL na API Key (unaweza kubonyeza Enter na kuziacha tupu).
3. Hiari: Legacy Backup API Base URL na API Key.
4. Cloudflare Worker URL: https://mayg-sms-bridge.mwiseco2025.workers.dev.
5. Device ID (default: mayg-android-01).
6. Bridge Enrollment Secret (inaingizwa bila kuonekana; lazima ilingane na ENROLLMENT_SECRET iliyowekwa kwenye Worker).

MAYG hutengeneza Device Token yenyewe na kuhifadhi mipangilio kwenye faili .env. Faili hilo hulindwa kwa ruhusa 600 pale Android/Termux inapounga mkono. Usiliweke GitHub, usilitume kwa mtu, wala usishiriki API keys au tokens.

Wizard itaendeshwa mara ya kwanza tu. Hakikisha Worker URL na Enrollment Secret vipo; bila hivyo kifaa hakiwezi kujiunga na Bridge. API key ya AI si lazima wakati wa setup: MAYG itaanza ikiwa majibu ya AI yamezimwa, kisha Admin ataongeza provider kupitia Dashboard.

## Msaidizi wa Mmiliki

Namba ya msaidizi husajiliwa moja kwa moja ndani ya Termux baada ya mmiliki mkuu kuthibitishwa. Simamisha MAYG, kisha endesha:

~~~bash
cd ~/MAYG-ASSISTANCE
python main.py --configure-assistant
~~~

Ingiza namba ya msaidizi kwa muundo wa kimataifa na uthibitishe kwa kuandika NDIYO. Namba huhifadhiwa kwenye SQLite ya kifaa, si kwenye .env. Msaidizi anaweza kutumia amri za uendeshaji na majaribio kama mmiliki, lakini hawezi kubadilisha ENV, API keys, tokens za kifaa, siri za Bridge au namba/uthibitisho wa mmiliki mkuu. Ruhusa zake zinafanya kazi tu baada ya mmiliki mkuu kuthibitishwa. Kuondoa ruhusa: `python main.py --remove-assistant`.

## Uthibitisho wa mmiliki na kuwasha AI

Baada ya kuanza, MAYG itaonyesha code ya uthibitisho. Tuma SMS kutoka namba ya mmiliki kwenda kwenye SIM ya simu inayoendesha MAYG:

~~~text
.thibitisha CODE
~~~

Majibu ya AI huanza yakiwa yamezimwa. Baada ya uthibitisho, jaribu modeli:

~~~text
.jaribu modeli zote
~~~

Kisha washa:

~~~text
.anza
~~~

MAYG hutumia modeli zenye bei ya input na output iliyo wazi kuwa sifuri, au modeli za free-tier kwa Groq, Gemini na Cloudflare pale Admin anapowasha uthibitisho wa mpango wa bure wa akaunti hiyo. Free-tier mode si dhamana ya kutokuwa na billing: hakikisha billing imezimwa na masharti ya provider yanaruhusu matumizi ya bure. Modeli huchaguliwa kwa kuzingatia modeli kuu/akiba; ikifeli, MAYG hujaribu hadi modeli nne kwa kila jibu. Mfumo hupendelea kujaribu providers tofauti kwanza, kisha hujaribu modeli nyingine za provider ileile pale hakuna provider mwingine mwenye modeli ya bure iliyothibitishwa. Modeli za tool-call-only, audio, image, video na embedding hazitumiki kwenye mazungumzo ya kawaida. Orodha ya modeli huwekwa kwenye cache na husafishwa upya provider anapoongezwa au kufutwa. Ikiwa hakuna modeli salama iliyothibitishwa au zote zikifeli, haitatuma jibu la AI.

## Amri za mmiliki

| Amri | Kazi |
|---|---|
| .msaada | Orodha ya amri |
| .hali | Hali ya MAYG, AI na Bridge |
| .anza | Washa majibu ya AI baada ya ukaguzi |
| .simama | Simamisha majibu ya AI; control process hubaki hai |
| .jaribu modeli zote | Jaribu modeli za provider kuu na backup |
| .hali ya modeli | Idadi na modeli iliyotumika mwisho |
| .hali ya akili | Hali ya AI na hitilafu ya mwisho |
| .jaribu usalama | Jaribio la vichujio vya usalama |
| .endelea kuchata na +255... | Kabidhi mazungumzo kwa bot |
| .simamisha kuchata na +255... | Rudisha mazungumzo kwa mmiliki |
| .anzisha mazungumzo na +255... | Anzisha mazungumzo mapya ya bot |
| .funga mazungumzo na +255... | Funga session bila kubadilisha umiliki |
| .maendeleo ya mazungumzo na +255... | Angalia hali ya mazungumzo |
| .mazungumzo yanayoendelea | Orodha ya mazungumzo ya bot |
| .token mpya Jina [manager|viewer] [siku] | Tengeneza token ya kuingia dashboard |

Ujumbe wenye viashiria vya OTP, PIN, password au taarifa za kifedha hufichwa kwenye Bridge na haupelekwi kwa AI. Mfumo huanza ukiwa umezimwa mpaka mmiliki au manager awashe.

## Makundi ya command za MAYG

Tuma `.msaada` kuona makundi; kisha tumia `.msaada mfumo`, `.msaada ai`, `.msaada env`, `.msaada sms`, `.msaada mazungumzo`, `.msaada mmiliki`, `.msaada usalama`, `.msaada bridge`, `.msaada dashboard` au `.msaada diagnostics` kuona amri za kundi.

Amri za ziada zilizopo ni pamoja na:
- AI: `.ai hali`, `.ai washa`, `.ai zima`, `.ai jaribu`, `.ai jaribu zote`, `.ai modeli`, `.ai modeli sasa`, `.ai modeli kuu`, `.ai modeli akiba`, `.ai modeli badilisha`, `.ai cache futa`, `.ai hitilafu`, `.ai ripoti`.
- SMS: `.sms hali`, `.sms zilizopokelewa`, `.sms zilizotumwa`, `.sms historia`, `.sms tafuta +255...`, `.sms hesabu`, `.sms sync`, `.sms test`, `.sms ruhusa`.
- Mazungumzo: `.kabidhi +255...`, `.rudisha +255...`, `.kabidhi zote`, `.rudisha zote`, `.mazungumzo hali +255...`, `.mazungumzo historia +255...`, `.mazungumzo anzisha +255...`, `.mazungumzo funga +255...`, `.mazungumzo yanayoendelea`.
- Usalama: `.usalama hali`, `.usalama jaribu`, `.usalama ripoti`, `.usalama historia`, `.usalama zuia +255...`, `.usalama ruhusu +255...`.
- Bridge/Dashboard: `.bridge hali`, `.bridge test`, `.bridge sync`, `.bridge kifaa`, `.bridge token`, `.dashboard hali`, `.dashboard token mpya Jina [manager|viewer] [siku]`, `.dashboard token orodha`, `.dashboard token futa USER_ID`, `.dashboard ruhusa`.
- Utambuzi: `.diagnostics`, `.diagnostics ai`, `.diagnostics sms`, `.diagnostics bridge`, `.diagnostics storage`, `.diagnostics security`, `.backup tengeneza`, `.backup hali`, `.cache futa`, `.matengenezo`.

### Mabadiliko ya ENV na mmiliki

Siri haziwekwi kwenye SMS. Simamisha MAYG kabla ya kubadili mipangilio:
- `python main.py --configure-env` — kubadili API URL/key, Bridge URL, Device ID, timeout au poll interval; API keys huingizwa kwa njia iliyofichwa.
- `python main.py --change-owner` — kuhamisha umiliki; mmiliki mpya lazima athibitishe kwa code.
- `python main.py --configure-assistant` — kusajili msaidizi bila kubadili ENV.
- `python main.py --remove-assistant` — kuondoa msaidizi.

Msaidizi anaweza kufanya majaribio, kusawazisha SMS, kusimamia mazungumzo na kutengeneza token za dashboard. Hawezi kubadili ENV, API keys, siri au mmiliki mkuu. `.usalama zuia` huzuia namba kufikishwa kwa AI lakini huhifadhi rekodi ya SMS kwa ukaguzi.

## AI Provider Manager (Admin)

Baada ya kuunganisha MAYG na Bridge, ingia kwenye [PWA Dashboard](https://mayg-sms-bridge.pages.dev) kwa token yenye role ya Admin, kisha fungua **AI Assistant**.

Usanidi wa provider una hatua nne:
1. **Weka provider:** chagua OpenRouter, Groq, Google Gemini, Cloudflare Workers AI, SambaNova au Cohere; weka API key. Cloudflare inahitaji pia Account ID. Kwa Groq, Gemini na Cloudflare unaweza kuwasha free-tier mode tu baada ya kuthibitisha kuwa akaunti iko kwenye mpango wa bure.
2. **Thibitisha kisha hifadhi:** MAYG hutuma ombi la kusoma katalogi ili kuthibitisha key, URL na ruhusa. Provider ikikataa key, MAYG haiihifadhi.
3. **Gundua modeli:** MAYG huuliza katalogi ya provider uliyochagua pekee na kuonyesha modeli pamoja na hali ya uthibitisho wa bei.
4. **Jaribu na chagua:** andika prompt, jaribu modeli zilizothibitishwa, kisha weka modeli iliyofaulu kuwa modeli kuu. Modeli nyingine zilizothibitishwa hubaki kama fallback ya kiotomatiki kutoka providers tofauti.

MAYG inaruhusu majaribio na matumizi ya AI kwa modeli tu ambazo metadata yake inaonyesha wazi kuwa gharama ya input na output ni sifuri, au ambazo zimeruhusiwa na free-tier mode ya provider inayoungwa mkono baada ya Admin kuthibitisha masharti ya akaunti. Modeli nyingine huonekana kama **hazijathibitishwa** na haziwezi kuchaguliwa. Free trial, credits au mgao wa kila siku si uthibitisho wa bei ya modeli kuwa $0/$0.

API keys huingizwa kupitia Admin Dashboard na kuhifadhiwa kwenye faili .env ya Termux lenye ruhusa 600. Payload ya API key husimbwa kwa AES-GCM ndani ya foleni ya D1 na kufunguliwa tu na kifaa kilichoidhinishwa kinapoichukua. Key inayoonyeshwa kwa Admin ni ya muda mfupi na sehemu yake hujisafisha baada ya sekunde 20; amri nyeti ambazo hazijakamilika hufutwa baada ya sekunde 120. Usishiriki API keys au Worker secrets.
## PWA Dashboard

Fungua: https://mayg-sms-bridge.pages.dev

Ingia kwa token iliyotengenezwa kwa amri ya token mpya. Dashboard huonyesha hali ya kifaa, matukio ya SMS na historia ya amri. Pia inaweza kutuma SMS, kuwasha/kuzima AI, kusawazisha contacts/historia, na kukabidhi au kurudisha mazungumzo kwa namba maalum.

Simu yenye Termux lazima iwe online ili ichukue amri kutoka dashboard na kutuma SMS. PWA inaweza kusakinishwa kupitia browser inayoiunga mkono.

## Mipaka ya majaribio

GitHub Actions huendesha compile checks na unit tests. Hizo hazithibitishi zenyewe utendaji wa SIM, ruhusa za Android, API key halisi, modeli za provider, D1/Worker au SMS za moja kwa moja. Fanya majaribio ya kifaa na akaunti kabla ya kutumia mfumo kwa ujumbe halisi.
