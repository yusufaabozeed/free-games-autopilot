# Free Games Autopilot (Epic Games + Steam)

سيستم أوتوميشن مجاني يعمل على **GitHub Actions** كل 6 ساعات لمتابعة واستلام الألعاب المدفوعة التي تصبح مجانية مدى الحياة (100% Off / Mystery Games) على **Epic Games Store** و **Steam**.

## كيف يعمل السيستم؟
1. **Steam (استلام تلقائي بالكامل)**: يبحث في متجر Steam عن الألعاب المدفوعة بخصم 100% (وليست Free-to-Play العادية)، ويضيفها تلقائياً لمكتبتك عبر `addfreelicense`، ويرسل لك إشعاراً فورياً على Telegram أو Discord.
2. **Epic Games Store (مراقبة + رابط استلام بضغطة واحدة)**: يفحص API متجر Epic الرسمي كل 6 ساعات، وبمجرد نزول اللعبة المجانية الأسبوعية أو اليومية (Mystery Game)، يرسل لك إشعاراً فورياً برابط **1-Click Checkout** (`store.epicgames.com/purchase?offers=...`).
   - *ملحوظة تقنية:* متجر Epic يحظر المتصفحات المخفية (Headless) على سيرفرات السحابة بـ hCaptcha. إذا كنت تريد استلام ألعاب Epic **بدون أي ضغطة** على جهازك، يمكنك تثبيت الإضافة المجانية مفتوحة المصدر [Free Game Claimer (`spin311/epic-free-games-claim`)](https://github.com/spin311/epic-free-games-claim) على Chrome أو Firefox بجانب هذا السيستم، لأنها تستخدم جلسة متصفحك الحقيقية بدون طلب كلمة السر.

## خطوات التشغيل على GitHub Actions (في 3 دقائق)
1. أنشئ Repository خاص (**Private**) على GitHub وارفع هذه الملفات بداخله.
2. من إعدادات الـ Repo: ادخل على **Settings → Secrets and variables → Actions → New repository secret** وأضف:
   - `TELEGRAM_BOT_TOKEN` و `TELEGRAM_CHAT_ID` (أو `DISCORD_WEBHOOK_URL`) لاستقبال الإشعارات.
   - `STEAM_LOGIN_SECURE` و `STEAM_SESSION_ID` *(اختياري — للتفعيل التلقائي على Steam)*: افتح `store.steampowered.com` وأنت مسجل دخول، اضغط `F12` → `Application` → `Cookies` وانسخ قيمتي `steamLoginSecure` و `sessionid`.
   - `EPIC_COUNTRY` *(اختياري، الافتراضي `EG`)*.
3. من تبويب **Actions** اضغط **Run workflow** للتجربة فوراً، وبعدها سيعمل تلقائياً كل 6 ساعات ويحفظ سجل الألعاب في `data/state.json`.

## التجربة محلياً (Local Dry Run)
```bash
pip install -r requirements.txt
python main.py --dry-run
```
