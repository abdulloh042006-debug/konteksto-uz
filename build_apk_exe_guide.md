# KONTEKSTO UZ — Veb-sayt, Android `.APK` va Windows `.EXE` yig‘ish qo‘llanmasi

Yuqoridagi **`www/`** papkasi (index.html, manifest.json, ikonkalar) va **`backend.py`** fayllari bitta papkaga joylashtirilgach, loyihani uchala platforma (Web, Android APK, Windows EXE) uchun quyidagi bosqichlar orqali tayyorlashingiz mumkin.

---

## 1. Loyiha papkasi tuzilishi

Kompyuteringizda `konteksto-uz` nomli papka oching va ikkala faylni ichiga joylang:

```text
konteksto-uz/
├── www/
│   ├── index.html            <-- Veb, APK va Electron uchun asosiy fayl
│   ├── manifest.json         <-- PWA va mobil o'rnatish sozlamalari
│   ├── sw.js                 <-- Service worker (veb-versiya oflayn ishlashi uchun)
│   ├── icon.svg              <-- Vektor ikonka (brauzer tabi uchun)
│   ├── icon-192.png          <-- PWA ikonka (Android/Chrome o'rnatish uchun)
│   ├── icon-512.png          <-- PWA ikonka (katta)
│   └── icon-maskable-512.png <-- Android "maskable" (yumaloq/kvadrat) ikonka
├── backend.py                <-- 30 000+ so'zlik Python AI serveri
├── uzbek_words.txt           <-- O'zbekcha so'zlar lug'ati (ixtiyoriy, avtomatik yaratiladi)
└── requirements.txt
```

---

## 2. Veb-sayt sifatida ishga tushirish (Web)

### A) Tezkor va bepul variant (Oflayn AI bilan)
`index.html` fayli hech qanday serversiz to‘liq ishlaydi. Uni quyidagi bepul xizmatlardan biriga yuklashingiz kifoya:
1. **Netlify Drop**: `app.netlify.com/drop` saytiga `www` papkasini tashlang — 10 soniyada tayyor havola olasiz.
2. **Vercel / GitHub Pages**: `index.html` faylini GitHub repozitoriyasiga joylab, GitHub Pages ni yoqing.

### B) To‘liq 30 000+ so‘zli Hugging Face AI Server bilan
1. `requirements.txt` faylini yarating:
```text
fastapi>=0.115.0
uvicorn>=0.32.0
numpy>=1.26.0
sentence-transformers>=3.0.0
pywebview>=5.3
```
2. Kutubxonalarni o‘rnating va serverni ishga tushiring:
```bash
pip install -r requirements.txt
python backend.py
```
3. Brauzerda **`http://localhost:8000`** manzilini oching.
4. Yangi kunlik yashirin so‘z qo‘shish (kosinus o‘xshashligi $\cos(\theta) = \frac{\mathbf{a} \cdot \mathbf{b}}{\|\mathbf{a}\|\|\mathbf{b}\|}$ orqali oldindan hisoblanadi):
```bash
python backend.py --new-game samarqand
```

> **Yangilash:** saytni qayta joylaganingizda `www/sw.js` ichidagi `CACHE_VERSION` raqamini oshiring (`v1` → `v2`), shunda foydalanuvchilar yangi versiyani oladi.

> **30 000+ o‘zbekcha so‘zlar bazasi:** `uzbek_words.txt` fayliga har qatorga bittadan o‘zbekcha so‘z (masalan, O‘zbekcha Vikipediya yoki Leipzig Corpora korpusidan olingan ot, sifat va fe’llar) joylashtirsangiz, `backend.py` ularni avtomatik tozalab, barcha vektorlarni `embeddings.npy` fayliga saqlaydi.

---

## 3. Android `.APK` fayl yig‘ish (Capacitor orqali)

Android ilova yaratish uchun **Node.js** va **Android Studio** (SDK + Gradle) o‘rnatilgan bo‘lishi kerak.

### 1-qadam: Capacitor loyihasini sozlash
`konteksto-uz` papkasida terminal ochib, quyidagi buyruqlarni bajaring:

```bash
npm init -y
npm install @capacitor/core @capacitor/cli @capacitor/android
npx cap init "Konteksto UZ" "uz.konteksto.app" --web-dir www
```

### 2-qadam: `capacitor.config.json` faylini tekshirish
```json
{
  "appId": "uz.konteksto.app",
  "appName": "Konteksto UZ",
  "webDir": "www",
  "android": {
    "allowMixedContent": true
  }
}
```

### 3-qadam: Android loyihasini qo‘shish va `.APK` yig‘ish
```bash
npx cap add android
npx cap sync android
```

> **Android ikonkasi:** `www/icon-512.png` dan Android ekran o‘lchamlariga avtomatik ikonka yaratish uchun `assets/icon-only.png` (1024x1024) tayyorlang (`icon.svg` ni Inkscape yoki onlayn SVG→PNG orqali kattalashtiring), so‘ng:
> ```bash
> npm install -D @capacitor/assets
> npx capacitor-assets generate --android
> ```

Keyin **APK** faylni terminal orqali yig‘ing (yoki `npx cap open android` bilan Android Studio da ochib *Build → Build APK(s)* bosing):

```bash
cd android
./gradlew assembleDebug
```

Tayyor `.APK` fayl manzili:
`android/app/build/outputs/apk/debug/app-debug.apk`

> **Maslahat:** Agar ilovangiz 30 000 so‘zlik Python serveringizga ulanishini istasangiz, `backend.py` ni VPS / Render / Railway ga joylab, ilovaning **Sozlamalar ⚙️** bo‘limiga server URL manzilini (masalan, `https://api.konteksto.uz`) kiriting.

---

## 4. Windows `.EXE` fayl yig‘ish (2 xil usul)

### 1-usul: Electron orqali (Eng yengil va tezkor `.exe`)
1. `konteksto-uz` papkasida `electron-main.js` faylini yarating:
```javascript
const { app, BrowserWindow } = require("electron");
const path = require("path");

function createWindow() {
  const win = new BrowserWindow({
    width: 500,
    height: 820,
    minWidth: 380,
    minHeight: 620,
    autoHideMenuBar: true,
    title: "KONTEKSTO UZ",
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true
    }
  });
  win.loadFile(path.join(__dirname, "www", "index.html"));
}

app.whenReady().then(createWindow);
app.on("window-all-closed", () => {
  if (process.platform !== "darwin") app.quit();
});
```

2. `package.json` fayliga Electron va `electron-builder` qo‘shing:
```json
{
  "name": "konteksto-uz",
  "version": "1.0.0",
  "main": "electron-main.js",
  "scripts": {
    "start": "electron .",
    "build-exe": "electron-builder --win nsis"
  },
  "build": {
    "appId": "uz.konteksto.desktop",
    "productName": "Konteksto UZ",
    "files": ["electron-main.js", "www/**/*"],
    "win": {
      "target": "nsis",
      "icon": "assets/icon.ico"
    }
  }
}
```

> **Windows ikonkasi:** `www/icon-512.png` (yoki `icon.svg`) dan `256x256` o‘lchamli `assets/icon.ico` yarating (masalan, icoconvert.com orqali).

3. Paketlarni o‘rnating va `.EXE` o‘rnatuvchi faylni yig‘ing:
```bash
npm install --save-dev electron electron-builder
npm run build-exe
```
Tayyor `.EXE` fayl **`dist/Konteksto UZ Setup 1.0.0.exe`** manzilida paydo bo‘ladi!

---

### 2-usul: Python + PyInstaller orqali (Backend bilan birga bitta `.exe`)
Agar Python AI serveri va interfeysni bitta mustaqil Windows dasturiga birlashtirmoqchi bo‘lsangiz:

```bash
pip install pyinstaller pywebview
pyinstaller --onefile --windowed --name "KontekstoUZ" --add-data "www;www" backend.py
```
`--add-data "www;www"` butun `www` papkasini (index.html, manifest.json, ikonkalar) EXE ichiga joylaydi. Ishga tushirishda `--desktop` rejimini standart qilish uchun `backend.py` oxiridagi `else` qismida `run_desktop_window(args.port)` ni chaqirish kifoya. Tayyor dastur **`dist/KontekstoUZ.exe`** ichida yaratiladi.