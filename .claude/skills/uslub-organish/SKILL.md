---
name: uslub-organish
description: Behruzning yozish uslubini Telegramdan o'rganish va profilni yangilash (eksport → profil → tekshiruv). "uslubni yangila", "profilni qayta qur", "uslub o'rgan" deyilganda ishlat.
---

# Uslub o'rganish

Faqat Behruzning kompyuterida (session shu yerda) ishlaydi. Bulutli sessiyada Telegramga ulanma.

1. Session borligini tekshir: `data/session.txt`. Yo'q bo'lsa Behruzdan `python -m jb.login` ni o'zi ishga tushirishini so'ra (kod va parolni sen ko'rma/so'rama).
2. Eksport: `python -m jb.learn.export_history --exclude <Behruz aytgan odamlar>`. Behruzdan avval so'ra: qaysi suhbatlar chiqarib tashlansin (oila, nozik masalalar).
3. Profil: `python -m jb.learn.build_profile --llm`.
4. `data/style/profile.md` va `samples.jsonl` ning 20 tasini o'qib chiq. Tekshir: shaxsiy ma'lumot qolmaganmi, uslub tavsifi haqiqatga mosmi. Ortiqchani olib tashla, xatosini tuzat.
5. Behruzga xulosa ber: nechta xabar o'rganildi, uslub xususiyatlari (uzunlik, emoji, tillar), nimani aniqlashtirish kerak. Xabar matnlarini ommaviy ko'chirma qilma.
6. `python -m jb.sim` bilan 5-6 turli xabarda sinab ko'r va natijani ko'rsat.

Qoida: `data/` ichidagi hech narsani commit qilma.
