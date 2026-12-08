# JB — Behruzning Telegram yordamchisi

JB sizning shaxsiy Telegram akkauntingizda ishlaydi va **sizning uslubingizda, o'zbekcha** salomlashuv va qisqa suhbatlarda javob beradi. Muhim narsa bo'lsa — javob bermaydi, **sizga xabar beradi**.

## Qanday ishlaydi

```
kelgan xabar ──► triage (qoidalar → Haiku)
                  ├─ routine   → Sonnet uslubingizda javob tayyorlaydi
                  │                 ├─ draft rejimi: Saved Messages'da qoralama → siz tasdiqlaysiz
                  │                 └─ auto rejimi : o'zi yuboradi (4 almashinuvdan keyin sizga uzatadi)
                  ├─ important → sizga 🔔 xabar (pul, shoshilinch, kelishuv, VIP...)
                  └─ unsure    → sizga 🔔 xabar, bot jim
```

Xavfsizlik: faqat shaxsiy chatlar · guruh va botlarga tegmaydi · siz suhbatga o'zingiz yozsangiz bot jim turadi · fakt to'qimaydi, va'da bermaydi · `[ESCALATE]` — javob bera olmasa sizga uzatadi · AI ekanini so'rashsa yolg'on gapirmaydi.

## O'rnatish (o'z kompyuteringizda)

```bash
git clone https://github.com/roziyevbehroz-tech/JB.git && cd JB
python -m venv .venv && .venv\Scripts\activate      # Windows; Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env                              # Linux/Mac: cp
```

1. [my.telegram.org/apps](https://my.telegram.org/apps) dan `api_id` / `api_hash` → `.env` ga.
2. `ANTHROPIC_API_KEY` → `.env` ga.
3. `python -m jb.login` — telefon, kod, (2FA parol). Session `data/session.txt` ga yoziladi.

## Uslubni o'rgatish

```bash
python -m jb.learn.export_history --exclude @kimdir      # o'zingiz yozgan xabarlar → data/raw (lokal)
python -m jb.learn.build_profile --llm                   # statistika + namunalar + uslub tavsifi
```
So'ng `data/style/profile.md` ni o'qib, xato joylarini **qo'lda tahrirlang**. `about_me.example.md` ni `data/about_me.md` ga nusxalab to'ldiring.

## Sinash (Telegramsiz)

```bash
python -m jb.sim
```

## Ishga tushirish

```bash
python -m jb.bot
```
"Saved Messages"da: `.mode draft|auto|off` · `.status` · `.send <id> [o'z matningiz]` · `.skip <id>`.

**Tavsiya:** avval 1-2 hafta `draft` rejimida yuring. Qoralamalar yoqqanda `auto` ga o'ting.

## Maxfiylik

`data/` va `.env` git'ga **kirmaydi**. Session fayli akkauntingizga to'liq kirish beradi — hech kimga bermang. Eksport faqat sizning xabarlaringizni (va undan oldingi suhbatdosh gapini kontekst sifatida) saqlaydi; ismlar saqlanmaydi, chat ID'lari xeshlanadi, havola/telefon/email namunalardan olib tashlanadi.

## Telegram qoidalari haqida

Shaxsiy akkauntni avtomatlashtirish (userbot) Telegram shartlariga ko'ra spam va ommaviy xabar uchun ishlatilmasligi kerak. JB faqat **kelgan xabarga, bitta-bittaga javob beradi**, o'zi birinchi yozmaydi — bu xavfni kamaytiradi, lekin nol qilmaydi. Mas'uliyat egasida.

## Testlar

```bash
python -m pytest -q
```
