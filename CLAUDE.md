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
- [x] Nuqta-belgi tekshiruvi: Behruz (2026-12-08) o'zi xabar oxiriga deyarli hech qachon nuqta qo'ymasligini aytdi — nuqta belgi sifatida qoladi. Eksportdan keyin `ends_with_punct_ratio` bilan baribir tasdiqlash
- Sinov sozlamasi (2026-12-08): Behruzning 3 ta akkaunti bor — 2 ta asosiy (faqat uslub eksporti uchun, `data/raw/main1.jsonl` + `main2.jsonl` → `messages.jsonl`; ularning sessionlari eksportdan keyin log_out qilinib o'chirildi) va 1 ta yangi sinov akkaunti (`data/session.txt`, bot shu yerda `auto` rejimida). Behruz asosiy akkauntdan sinov akkauntiga yozib sinaydi. Eksport: 2502 xabar, nuqta bilan tugash 4% — marker ishlaydi
- **Egasi-yozdi jimligi (2026-12-08, Behruz tasdiqladi):** egasi suhbatga o'zi yozsa bot `JB_TAKEOVER_MIN` daqiqa jim turadi — Behruzga bu yoqdi, shunday qolsin. Xizmat/bo'sh chiquvchi xabarlar hisobga olinmaydi (`policy.is_owner_written`)
- [x] Belgi: javob `?`/`!` bilan tugasa nuqta qo'yilmaydi ("?." botni oshkor qiladi). Bot javobdan oldin xabarni o'qildi qiladi (✓✓)
- [x] Haqiqiy Telegramda birinchi sinov (2026-12-08): auto rejimida uslubga mos javoblar — Behruzga yoqdi

## JB mobil ilova — asosiy yo'nalish (Behruz qarori, 2026-12-08)
Boshqaruv Saved Messages buyruqlari orqali EMAS, alohida **JB mobil ilovasi** orqali bo'ladi. Saved Messages'dan so'rash g'oyasi rad etildi (noqulay, ko'rmay qolish mumkin). Hozirgi bot xatti-harakatini Behruz so'ramaguncha o'zgartirma.
- **Qoida:** bot kim bilan gaplashayotganini bilmasdan javob bermasligi kerak, "hozi aytaman" kabi vaqt yutar javoblar insoniy emas — kerak emas. Bilmagan narsani imkon qadar aniqlab javob bersin
- Ilovada bo'ladiganlar: rejim (on/off/auto/draft), barcha sozlamalar (jimlik daqiqasi va h.k.), **kontaktlar ma'lumoti** (kim, qanday munosabat, "siz"/"sen", eslatmalar), **about me**, **hozirgi holat** (masalan "darsdaman, 18:00gacha") — hammasi xotirada saqlanadi
- Bildirishnoma: kimdir yozganda baland ovoz/signal; bildirishnomaning o'zidan to'g'ridan-to'g'ri foydalanuvchiga yoki JB'ga javob yozish
- Keyinchalik: ilova orqali telefonning boshqa qismlariga (kalendar, holat, joylashuv va h.k.) ruxsat — bot doimiy o'rganib boradi. Chegara: pul, va'da, uchrashuv, kelishuvni bot o'zi hal qilmaydi
- Platforma: **Android** (Behruz telefoni). Chuqur ruxsatlar kerak (NotificationListener, baland signal, keyin kalendar/holat) → tavsiya: Kotlin + Jetpack Compose. **Android Studio ishlatilmaydi** (Behruz noutbuki ko'tarmaydi): APK GitHub Actions'da bulutda yig'iladi, Behruz tayyor APK'ni telefonga o'rnatadi
- Xarajat: Behruz ortiqcha xarajatni xohlamaydi (API uchun $5 to'lagan) → server bepul variantda bo'lsin. **Tanlov: Google Cloud e2-micro (Always Free)**: us-central1/us-west1/us-east1, Standard persistent disk ≤30 GB, $1 byudjet ogohlantirishi. SSH kaliti shu kompyuterda: `~/.ssh/jb_gcp` (foydalanuvchi `behruz`)
- Arxitektura oqibati: bot serverda 24/7 ishlashi va ilova bilan gaplashadigan himoyalangan API bo'lishi kerak → server joylash ilovadan oldin

## Qolgan ishlar
- [ ] `data/about_me.md` ni to'ldirish (keyin ilova orqali)
- [ ] Kontaktlar toifalari (oila/do'st/o'quvchi) bo'yicha alohida uslub va qoidalar (keyin ilova orqali)
- [ ] Ovozli xabarni matnga o'girish (Whisper) — hozir "unsure" deb sizga uzatiladi
- [ ] Kunlik xulosa: bot kun oxirida kim yozgani va nima qilingani haqida hisobot yuborsin
- [x] Serverga joylandi (2026-12-08): GCP loyiha `jb-bot-517116` ("My Billing Account 1", boshqa loyihalarsiz), VM `jb-bot` us-central1-a, e2-micro, 30 GB pd-standard, backup/Ops Agent o'chiq, 1 GB swap, tashqi IP ephemeral (manzili faqat lokal `~/.ssh/config` da). Byudjet `jb-limit` $1 (50/90/100% email). Kod `/home/behruz/jb`, systemd xizmati `jb-bot` (Restart=always). Kirish: `ssh jb-server` (`~/.ssh/config` aliasi, kalit `~/.ssh/jb_gcp`); log: `sudo journalctl -u jb-bot -f`
  - **Botni kompyuterda ishga tushirma** — o'sha `session.txt` serverda ishlayapti, ikki joyda bir vaqtda ishlatish akkauntni xavf ostiga qo'yadi
  - Yangilash: kodni (data/ va .env'siz) serverga ko'chirib `sudo systemctl restart jb-bot`. `data/raw` serverga ko'chirilmaydi (faqat kompyuterda)
  - [ ] Birinchi oy oxirida Billing'da e2-micro va tashqi IP haqiqatan $0 ekanini tekshirish
