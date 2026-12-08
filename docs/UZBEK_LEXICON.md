# Konteksto UZ — o'zbekcha lug'at

## Ilovadagi lug'at

www/lexicon-data.json — lug'atning yagona manba fayli. www/lexicon-data.js shu JSON'dan scripts/build_lexicon_assets.py orqali hosil qilinadi va brauzer/offline o'yin uchun yuklanadi.

Curated paket tarkibi:
- 2 275 ta adabiy so'z (eski 649 ta o'yin lug'ati va 1 626 ta yangi mavzuli so'z);
- 188 ta hududiy sheva so'zi;
- jami 2 463 ta unikal so'z;
- dublikat yo'q, so'z kalitlari ASCII lotin a-z va apostrof bilan tekshirilgan.

Sozlamalarda ikki rejim:
- Adabiy — 2 275 ta so'z, shevalarsiz;
- Adabiy + shevalar — besh hududdan 188 ta so'z ham qo'shiladi.

Sheva so'zi taxmin natijasida hudud belgisi bilan ko'rinadi; so'z ustida sichqoncha turganda adabiy muqobili va izohi ko'rsatiladi.

## Semantik baholash

Oldingi 649 ta so'zning qo'lda tuzilgan semantik vektorlari saqlanadi. Yangi adabiy so'zlar mavzu kategoriyasi bo'yicha boshlang'ich vektor oladi; shevalar esa adabiy muqobili yoki sheva kategoriyasiga bog'lanadi. Bu offline rejimda lug'atga kirishni ta'minlaydi, ammo har bir yangi so'z uchun alohida leksik ma'no vektori emas.

Aniqroq semantik reyting uchun Sozlamalarda Python AI serveriga ulaniladi. Backend yangi o'yin yaratganda sentence-transformers embeddinglarini tanlangan lug'at rejimi bo'yicha hisoblaydi. Adabiy va sheva lug'atlari alohida keshlanadi; kesh imzosi lug'at tarkibini tekshiradi.

## Backend API

- GET /api/health — adabiy va to'liq lug'at hajmi.
- POST /api/game/start — { "secret_word": "kitob", "word_mode": "adabiy" } bilan rejimga mos yangi o'yin.
- GET /api/game/{id} — o'yin metama'lumotlari.
- POST /api/guess — o'sha o'yin rejimidagi so'zni tekshiradi.

Eski SQLite bazasida games.word_mode ustuni yo'q bo'lsa, init_db() uni adabiy qiymati bilan qo'shadi. Avvalgi o'yinlarning reyting yozuvlari o'zgartirilmaydi; yangi frontend yangi o'yinni tanlangan lug'at bilan yaratadi.

## Tekshirish va qayta yaratish

www/lexicon-data.json o'zgartirilgandan keyin:
    python scripts/build_lexicon_assets.py
    python scripts/validate_lexicon.py
    python scripts/check_frontend_syntax.py

CI ushbu buyruqlarning tekshiruv variantlarini ishga tushiradi.

## Katta korpus yig'ish

scripts/uzbek_corpus_collector.py — Python standart kutubxonasi bilan ishlaydigan yig'uvchi. U Hunspell/LibreOffice, GitHub wordlistlari, uzwiki/uzwiktionary va chastota lug'ati manbalarini birlashtirib, ASCII apostrof imlosiga normallashtiradi va mavjud baza bilan dublikatlarni olib tashlaydi.

Misol:
    py -3 scripts/uzbek_corpus_collector.py --existing www/lexicon-data.json --out-dir ./uzbek_baza --min-freq 3 --hf-limit 100000 --hf-min-count 100

Chuqur Wikipedia korpusi uchun --full-wiki va zarur bo'lsa --full-wiktionary parametrlaridan foydalaning. Xom korpus avtomatik ravishda Contexto o'yiniga qo'shilmaydi: unda qo'shimchali shakllar, atoqli otlar va OCR xatolari uchrashi mumkin. Avval tozalash, tekshirish va tahririy saralash talab qilinadi.

## Ma'no maydonlari

Keltirilgan adabiy lug'atdagi 1 626 yangi yozuvning meaning qiymati manba faylda bo'sh bo'lgan. Ular uchun ta'rif to'qib chiqarilmadi. Sheva yozuvlarida mavjud literary_uz va izohlar saqlangan.

Hozirgi paketda tashqi internet korpusidan yangi 50–100 mingta so'z import qilinmagan; bu collector vositasi bilan keyin alohida bajariladigan ish.
