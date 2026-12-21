# Baholash qoidalari

Bu qoidalar natijani ko'rishdan oldin yozilgan. Keyin o'zgartirilsa, sababi shu yerga yoziladi.

## Belgilash
| Belgi | Ma'nosi |
|---|---|
| TP | Rostdan kiritilgan bugni to'g'ri tushuntirgan topilma |
| FP | Noto'g'ri yoki ahamiyatsiz topilma |
| FN | Ma'lum bugni topa olmagan |
| Takror | Bitta bug haqida qayta topilma (alohida sanaladi) |

- To'g'ri qator raqami yetarli emas: tushuntirish haqiqiy xatoni aytishi kerak.
- Kutilmagan topilma qo'lda tekshiriladi. Rost bug chiqsa TP (precision uchun), lekin ma'lum buglar recall'iga qo'shilmaydi.
- precision = TP / (TP + FP); recall = topilgan ma'lum buglar / barcha ma'lum buglar.
- Takror topilma TP ham, FP ham sanalmaydi; soni alohida yoziladi.
- Toza o'zgarishdagi har bir topilma FP, faqat qo'lda tekshirilib rost bug chiqsa TP. Alohida metrika: bitta toza o'zgarishga FP soni.
- API xatosi yoki buzilgan JSON "toza" emas, alohida "failed" deb sanaladi.
- Faqat o'chirishdan iborat buglarni v1 topa olmaydi. Ular o'tkazib yuborilmaydi, FN bo'ladi.

## Har bir case uchun saqlanadi
repo, commit SHA, parent SHA, kutilgan bug va uni tuzatgan commit, manba turi (haqiqiy yoki teskari tuzatish).
Modelga kutilgan javob, tuzatish commiti va keyin yozilgan testlar **berilmaydi**.

## Bo'linish
Avval 5 case, keyin 20, so'ng 40. Dev va test boshidan ajratiladi. Prompt faqat dev'da yaxshilanadi.

## Cheklov
Ommaviy eski buglar model o'qigan ma'lumotda bo'lishi mumkin.
