# Dr. House — текст выступления (SK + RU)

Один докладчик, 3 минуты + 1 минута вопросов. Говорим **по-словацки**; русский — только
для докладчика, чтобы понимать смысл. Слайды: https://claude.ai/artifact/FvH3evM9E8E8rnwBn4cYki
(этот же текст лежит в заметках докладчика).

Принцип: не читать слайд. Слайд показывает цифры и названия, речь объясняет простыми
словами, **зачем** это и **как** программа работает — на примере одной пациентки.

Объём: ~390 словацких слов ≈ 3 минуты. Если на репетиции не укладываешься, сокращай
строки, помеченные *(можно убрать)*.

---

## 1. Обложка — 0:00–0:10

**SK:** Dobrý deň, sme tím Spica. Toto je Dr. House – pomocník pre lekára. Pomáha nájsť
skutočnú príčinu ochorenia, keď prvá diagnóza nie je správna.

**RU:** Добрый день, мы команда Spica. Это Dr. House — помощник врача. Он помогает найти
настоящую причину болезни, когда первый диагноз неверный.

## 2. Проблема — 0:10–0:40

**SK:** Predstavte si pacientku, ktorá má rýchly tep, horúčku a je zmätená. Lekári myslia
na vírus alebo na srdce. Liečba však nepomáha. Prečo? Lekár sa drží prvej myšlienky,
ktorá ho napadla. Pacientka nepovedala nič o očných kvapkách, lebo ich nepovažuje za liek.
A záznam z lekárne hovorí niečo iné ako pacientka. Presne takéto chyby chceme zachytiť.

**RU:** Представьте пациентку: учащённый пульс, температура, спутанность сознания. Врачи
думают о вирусе или о сердце. Но лечение не помогает. Почему? Врач держится за первую
мысль, которая пришла в голову. Пациентка ничего не сказала о глазных каплях, потому что
не считает их лекарством. А запись из аптеки говорит не то же, что пациентка. Именно такие
ошибки мы хотим ловить.

## 3. Как работает — 0:40–1:10

**SK:** Ako to funguje? Lekár napíše poznámku vlastnými slovami – po slovensky, po anglicky
alebo po rusky. Umelá inteligencia z textu vyberie príznaky, lieky a dátumy. Diagnózu však
nestanovuje. Tú počíta náš vlastný program podľa jasných pravidiel. Rovnaké údaje dajú vždy
rovnaký výsledok a každý krok sa dá skontrolovať. Na konci použijeme umelú inteligenciu už
len na to, aby výsledok vysvetlila jednoduchými slovami.

**RU:** Как это работает? Врач пишет записку своими словами — по-словацки, по-английски или
по-русски. Искусственный интеллект достаёт из текста симптомы, лекарства и даты. Но диагноз
он не ставит. Его считает наша собственная программа по понятным правилам. Одинаковые данные
всегда дают одинаковый результат, и каждый шаг можно проверить. В конце ИИ нужен только для
того, чтобы объяснить результат простыми словами.

## 4. Движок — 1:10–1:45

**SK:** Program pri každej chorobe zváži, ktoré príznaky vysvetľuje a ktoré nie. Spomeniem
štyri hlavné kontroly. Prvá: čas. Liek berieme do úvahy, len ak ho pacient začal užívať
v správnom čase pred príznakmi. Druhá: komu veriť. Záznam z lekárne má väčšiu váhu ako slová
pacienta. Tretia: ak liečba nepomohla, je to dôkaz proti tejto chorobe. A štvrtá,
najdôležitejšia: ak program nenájde príčinu, nehádá. Povie: vyžiadajte si záznamy o liekoch.
*(можно убрать)* Ďalšie kontroly vidíte na snímke.

**RU:** Для каждой болезни программа взвешивает, какие симптомы она объясняет, а какие нет.
Назову четыре главные проверки. Первая — время: лекарство учитывается, только если пациент
начал его принимать в нужное время до симптомов. Вторая — кому верить: запись из аптеки
весит больше, чем слова пациента. Третья — если лечение не помогло, это довод против этой
болезни. И четвёртая, самая важная: если программа не нашла причину, она не гадает. Она
говорит: запросите данные о лекарствах. *(можно убрать)* Остальные проверки — на слайде.

## 5. Демо — 1:45–2:25

*Переключиться в приложение: Demo cases → пациент с атропином. Если приложение не работает —
остаться на слайде 5 и кликнуть один раз (откроется правая часть «AFTER»).*

**SK:** Teraz vám to ukážem naživo. Na začiatku vedie vírusová infekcia, ale program ju
označil za pochybnú. Otrava zodpovedá príznakom, ale chýba príčina, preto nemôže byť prvá.
Program odporúča: vyžiadať záznamy z lekárne. Kliknem na tlačidlo. *(клик «Add pharmacy
records»)* Objavili sa očné kvapky s atropínom, ktoré pacientka začala užívať dva dni pred
príznakmi. Otrava je teraz na prvom mieste s 82 %, vírusová infekcia je zamietnutá. A program
ukazuje aj rozpor medzi slovami pacientky a lekárňou.

**RU:** Сейчас покажу вживую. В начале впереди вирусная инфекция, но программа пометила её
как сомнительную. Отравление подходит к симптомам, но нет причины, поэтому оно не может быть
первым. Программа советует: запросить записи из аптеки. Нажимаю кнопку. Появились глазные
капли с атропином, которые пациентка начала за два дня до симптомов. Отравление теперь на
первом месте с 82 %, вирусная инфекция отвергнута. И программа показывает противоречие между
словами пациентки и аптекой.

## 6. Результаты — 2:25–2:50

**SK:** Funguje to aj na ďalších prípadoch. Testovali sme dvadsať pacientov a zámerne sme
pokazili ich údaje: odstránili sme príznak, pridali falošný alebo znížili spoľahlivosť
zdrojov. Program aj tak takmer vždy našiel správnu príčinu. *(можно убрать)* Skúšali sme aj
prípady, ktoré program predtým nevidel. Dôležité je, že sme čísla v programe
neprispôsobovali našim prípadom. Výsledok stojí na logike, nie na náhode.

**RU:** Это работает и на других случаях. Мы проверили двадцать пациентов и специально
испортили их данные: убирали симптом, добавляли ложный или снижали надёжность источников.
Программа всё равно почти всегда находила правильную причину. *(можно убрать)* Пробовали и
случаи, которые программа раньше не видела. Важно, что мы не подгоняли числа в программе
под наши случаи. Результат держится на логике, а не на случайности.

## 7. Доверие — 2:50–2:55

**SK:** Všetky údaje sú vymyslené a program lekára nenahrádza – pomáha mu rozmýšľať.

**RU:** Все данные выдуманные, и программа не заменяет врача — она помогает ему думать.

## 8. Вопросы — 2:55–3:05

**SK:** Keď liečba nefunguje, Dr. House sa pýta prečo. Všetky podrobnosti – ako program
funguje, všetky čísla a ako ho spustiť – nájdete v súbore FEATURES.md v našom repozitári.
Ďakujeme, radi odpovieme na otázky.

**RU:** Когда лечение не работает, Dr. House спрашивает почему. Все подробности — как работает
программа, все цифры и как её запустить — в файле FEATURES.md в нашем репозитории. Спасибо,
с радостью ответим на вопросы.

---

## Словарик для докладчика

| SK | RU |
|---|---|
| príznak | симптом |
| liečba / liek | лечение / лекарство |
| záznam z lekárne | запись из аптеки |
| otrava | отравление |
| zamietnutá (diagnóza) | отвергнутый (диагноз) |
| pochybná | сомнительная |
| rozpor | противоречие |
| spoľahlivosť zdrojov | надёжность источников |
| snímka | слайд |
| umelá inteligencia | искусственный интеллект |
