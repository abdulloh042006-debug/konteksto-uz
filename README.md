# KONTEKSTO UZ

O'zbekcha so'z topish o'yini. Web/PWA, Android, iOS va Windows versiyalari.

## Yuklab olish

Android APK va Windows Setup/portable EXE:
[GitHub Releases](https://github.com/abdulloh042006-debug/konteksto-uz/releases/latest)

iOS: Apple signing sozlamalari berilganda iPhone uchun IPA ham Release'ga qo'shiladi. Signing kalitlari bo'lmasa, iOS Simulator buildi Actions artifact sifatida saqlanadi.

## Avtomatik build

Har bir `main` push va qo'lda ishga tushirilgan workflow Windows installer, Android APK va iOS Simulator buildini yaratadi. Versiya tegi yuborilganda tayyor distributivlar GitHub Release'ga qo'shiladi.

```bash
git tag v1.0.6
git push origin v1.0.6
```

## Windows Setup

Talab: Windows va Node.js 24 yoki yangiroq.

```bash
npm ci
npm run build-exe
```

Fayllar `dist/` ichida hosil bo'ladi.

## Android APK

Talab: Android Studio, Android SDK va JDK 21.

```bash
npm ci
npm run android:add
npm run build-apk
```

APK: `android/app/build/outputs/apk/debug/app-debug.apk`.

## iOS va iPhone

iOS loyihasini tayyorlash va Xcode'da ochish uchun macOS, Xcode 27 va Node.js 24 kerak:

```bash
npm ci
npm run ios:add
npm run ios:sync
npm run ios:open
```

iOS Simulator buildini GitHub Actions `xcode-27` runnerida yaratadi. Simulator ZIP faqat Xcode Simulator uchun; uni jismoniy iPhone'ga o'rnatib bo'lmaydi.

**iPhone'ga o'rnatiladigan IPA** uchun Apple Developer imzo sertifikati va mos provisioning profile kerak. GitHub repository Settings → Secrets and variables → Actions bo'limiga quyidagi secrets'larni qo'shing:

- `IOS_CERTIFICATE_BASE64`: Apple Distribution .p12 sertifikatining Base64 matni.
- `IOS_CERTIFICATE_PASSWORD`: .p12 fayl paroli.
- `IOS_PROVISION_PROFILE_BASE64`: App ID `uz.konteksto.app` uchun provisioning profile'ning Base64 matni.
- `IOS_TEAM_ID`: Apple Developer Team ID.
- `IOS_EXPORT_METHOD` (ixtiyoriy): `ad-hoc` (standart) yoki `app-store-connect`.

Ad Hoc tarqatish uchun provisioning profile ichiga o'rnatiladigan iPhone UDID'lari oldindan ro'yxatga olingan bo'lishi kerak. TestFlight/App Store tarqatish uchun App Store Connect profilidan foydalaning. Apple distribution talablari: [Apple Developer](https://developer.apple.com/help/account/provisioning-profiles/create-an-ad-hoc-provisioning-profile/).

Secrets'lar mavjud bo'lsa, workflow imzolangan `Konteksto-UZ.ipa` yaratib GitHub Actions artifactiga qo'shadi; versiya tegi orqali Release'ga ham qo'shadi. Secrets bo'lmasa, faqat Simulator artifacti yaratiladi.

P12 va provisioning profile fayllarini Windows PowerShell'da Base64 matniga aylantirish:

```powershell
[Convert]::ToBase64String([IO.File]::ReadAllBytes("C:\path\AppleDistribution.p12"))
[Convert]::ToBase64String([IO.File]::ReadAllBytes("C:\path\Konteksto.mobileprovision"))
```

Ad Hoc IPA'ni o'rnatish uchun iPhone UDID'i provisioning profile ichida bo'lishi shart. TestFlight uchun App Store Connect distribution profile ishlatiladi.

iOS platforma loyihasi build vaqtida Capacitor tomonidan yaratiladi; `ios/` papkasi Windows va Android kabi Git'ga kiritilmaydi.

## GitHub Pages va brauzer orqali foydalanish

Konteksto UZ veb-ilovasi `www/` ichida. GitHub Pages workflow shu papkani sayt sifatida chiqaradi:

- Sayt manzili: https://abdulloh042006-debug.github.io/konteksto-uz/
- Android va iPhone: Chrome/Safari orqali ochib, **Add to Home Screen / Bosh ekranga qo‘shish** bilan PWA sifatida o‘rnatish mumkin.
- Windows va boshqa kompyuterlar: brauzer orqali to‘g‘ridan-to‘g‘ri ishlaydi.
- Asosiy o‘yin oflayn rejimni qo‘llaydi; AI server rejimi uchun Sozlamalar ichida alohida API manzili kerak.

Birinchi marta GitHub Pages'ni yoqish uchun repository **Settings → Pages → Build and deployment → Source → GitHub Actions** tanlanishi kerak. Keyingi `main` pushlar saytni avtomatik yangilaydi.

## AI rejimi

Ilova oflayn o'yin rejimini qo'llab-quvvatlaydi. To'liq Python AI server rejimi uchun `backend.py` alohida serverda ishga tushirilishi va ilovaning Sozlamalar bo'limida API manzili ko'rsatilishi kerak.


## Kengaytirilgan o'zbekcha lug'at

Offline ilovada 2 275 ta adabiy o'zbekcha so'z bor. Sozlamalardan sheva rejimini yoqsangiz Xorazm, Vodiy, Toshkent, Buxoro–Samarqand va Qashqadaryo–Surxondaryo hududlarining 188 ta so'zi ham qo'shilib, jami 2 463 ta so'z bilan o'ynash mumkin. Sheva so'zlar hududi va adabiy muqobili bilan ko'rsatiladi.

Batafsil: [docs/UZBEK_LEXICON.md](docs/UZBEK_LEXICON.md).


## Offline semantik reyting

Oflayn o'yin endi keng mavzu kategoriyalarini so'z ma'nosining o'rnida ishlatmaydi. GitHub Actions bir marta `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` modeli bilan 2 463 ta lug'at yozuvi uchun normalizatsiyalangan embeddinglar yaratadi. Siqilgan vektorlar PWA, Android, iOS Simulator va Windows buildlariga qo'shiladi; o'yin paytida internet yoki backend talab qilinmaydi.

Vektorlarni qo'lda yaratish uchun Python va `scripts/requirements-semantic-vectors.txt` ni o'rnating, so'ng:

```bash
python scripts/build_semantic_vectors.py
python scripts/build_semantic_vectors.py --check
```

Oflayn reyting shu modelning vektorlaridan cosine similarity hisoblaydi. Python backend ham ayni modeldan foydalanadi, shuning uchun ikkala rejim bir xil semantik tayanchga ega bo'ladi.
