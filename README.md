# KONTEKSTO UZ

O'zbekcha so'z topish o'yini. Web/PWA, Android APK va Windows desktop versiyalari.

## Yuklab olish

Eng so'nggi tayyor Android APK va Windows Setup fayllari:
[GitHub Releases](https://github.com/abdulloh042006-debug/konteksto-uz/releases/latest)

## Avtomatik build

Har bir `main` push va qo'lda ishga tushirilgan workflow Windows installer hamda Android APK artifactlarini yaratadi.

Yangi GitHub Release chiqarish uchun versiya tegi yuboring:

```bash
git tag v1.0.1
git push origin v1.0.1
```

GitHub Actions Android APK, Windows NSIS Setup va portable EXE fayllarini yig'ib, bitta Release sahifasiga biriktiradi.

## Lokal build

### Talablar

- Node.js 22 yoki yangiroq
- Windows build uchun Windows
- Android lokal build uchun Android Studio, Android SDK va JDK 21

### Windows Setup

```bash
npm ci
npm run build-exe
```

Fayllar `dist/` ichida hosil bo'ladi.

### Android APK

```bash
npm ci
npm run android:add
npm run build-apk
```

APK manzili: `android/app/build/outputs/apk/debug/app-debug.apk`.

Android papkasi build vaqtida Capacitor tomonidan yaratiladi va Git'ga kiritilmaydi. GitHub Actions uni har buildda avtomatik hosil qiladi.

## AI rejimi

Ilova oflayn o'yin rejimini qo'llab-quvvatlaydi. To'liq Python AI server rejimi uchun `backend.py` alohida serverda ishga tushirilishi va ilovaning Sozlamalar bo'limida API manzili ko'rsatilishi kerak.
