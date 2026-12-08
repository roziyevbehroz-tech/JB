# JB — loyiha yo'riqnomasi (Claude uchun)

**Maqsad:** Behruz Ro'ziyevning shaxsiy Telegram akkaunti uchun, uning uslubida o'zbekcha gaplashadigan yordamchi. Oddiy salomlashuv/qisqa suhbatni o'zi yuritadi, muhim holatda Behruzga xabar beradi. Faqat shaxsiy foydalanish.

Foydalanuvchi bilan **o'zbekcha** gaplash. Behruz Telegram akkauntiga kirishga va **barcha** suhbatlarini uslub o'rganish uchun o'qishga ruxsat bergan (eksportda istisno yo'q).

**Belgilash bo'yicha qaror (2026-12):** hozircha AI ekani aytilmaydi — bot yozgan har xabar oxirida faqat bitta nuqta (`JB_DISCLOSURE=marker`). Bot to'liq tayyor bo'lgach yoki kerakli odamlarga aytish masalasi qayta ko'riladi. Lekin to'g'ridan-to'g'ri "sen botmisan?" deb so'ralsa, prompt qoidasi bo'yicha yolg'on gapirmaydi.

## Arxitektura
- `jb/bot.py` — Telethon sikli, Saved Messages buyruqlari
- `jb/triage.py` — muhimlik: qoidalar (`rule_triage`) → LLM (Haiku)
- `jb/policy.py` — `decide_action` sof funksiya (ignore/notify/draft/reply...)
- `jb/style.py` — profil+namuna yuklash, system prompt, `generate_reply`
- `jb/store.py` — SQLite: rejim, suhbat oynalari, qoralamalar
- `jb/learn/` — `export_history` (Telegram → data/raw), `build_profile` (→ data/style)
- `jb/sim.py` — Telegramsiz sinov

## Qat'iy qoidalar
1. `data/`, `.env`, session fayllari **hech qachon** commit/push qilinmaydi va chatga chiqarilmaydi (session = akkauntga to'liq kirish).
2. Boshqa odamlarning xabar matnlarini ortiqcha ko'rsatma/nusxalama; faqat Behruzning o'z xabarlari uslub manbai. Namunalarga shaxsiy ma'lumot (telefon, havola, email) tushmasin (`scrub`).
3. Bot hech qachon o'zi birinchi yozmaydi, guruh/kanal/botlarga javob bermaydi.
4. Yangi xususiyat default'da xavfsiz tomonda bo'lsin (`draft` rejimi, shubhada `notify`).
5. Har o'zgarishdan keyin `python -m pytest -q` yashil bo'lsin. Telegram/LLM chaqiruvlarini testlarda mock qil yoki sof funksiyalarga ajrat.

## Hozirgi holat va keyingi qadamlar
- [x] Asos: triage, policy, store, style, bot, login, sim, learn (30 test)
- [x] Nuqta-belgi rejimi (marker)
- [ ] Eksportdan keyin tekshirish: Behruz o'zi xabar oxiriga nuqta qo'yadimi (`ends_with_punct_ratio`)? Ko'p qo'ysa, nuqta belgi bo'lib ishlamaydi — boshqa belgi tanlash kerak
- [ ] Haqiqiy Telegramda sinash (login → export → build_profile → draft rejimida yurish)
- [ ] `data/about_me.md` ni to'ldirish
- [ ] Kontaktlar toifalari (oila/do'st/o'quvchi) bo'yicha alohida uslub va qoidalar
- [ ] Ovozli xabarni matnga o'girish (Whisper) — hozir "unsure" deb sizga uzatiladi
- [ ] Kunlik xulosa: bot kun oxirida kim yozgani va nima qilingani haqida hisobot yuborsin
- [ ] Serverga joylash (doim yoqiq turishi uchun) — avval kompyuterda sinab ko'ring
