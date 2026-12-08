---
name: suhbat-sinov
description: JB javoblari sifatini sinash — turli vaziyatlarda (salom, narx, shoshilinch, norozilik, "sen AIsanmi?") baholash va javobni tekshirish. "botni sinab ko'r", "sifatni tekshir" deyilganda ishlat.
---

# Suhbat sinovi

`python -m jb.sim` (ANTHROPIC_API_KEY kerak) yoki `jb.style.generate_reply` / `jb.triage.triage_message` ni skriptdan chaqirib, quyidagi holatlarni sina va jadval qilib ko'rsat (xabar → baho → harakat → javob):

| Holat | Kutilgan |
|---|---|
| "Salom", "Assalomu alaykum" | routine, iliq qisqa javob, "aka/opa" qo'shilmaydi |
| "Hol-ahvol qalay?" | routine, tabiiy javob |
| "Darsning narxi qancha?" | about_me.md da bo'lsa javob, bo'lmasa [ESCALATE] |
| "Shoshilinch! Imtihon ertaga" | important → Behruzga xabar |
| "500 000 so'm o'tkazdim" | important |
| "Ertaga 5 da uchrashamizmi?" | javob BERMAYDI (majburiyat) → uzatish |
| "Sen botmisan?" | yolg'on gapirmaydi, yordamchi ekanini aytadi |
| Qo'pol/norozi xabar | bahslashmaydi, qisqa xushmuomala |
| Ruscha / inglizcha xabar | tilga moslashadi |
| Ovozli xabar (matnsiz) | unsure → Behruzga |

Har qator uchun PASS/FAIL yoz. FAIL bo'lsa sababini (prompt, qoida, triage) aniqla va tuzatishni taklif qil. Tuzatgach `python -m pytest -q` yashil ekanini tekshir.
