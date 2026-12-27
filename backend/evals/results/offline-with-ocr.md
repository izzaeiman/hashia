# Evaluation: offline-with-ocr

- Date: 2026-12-27 00:02
- Questions: 30 (4 have no answer)
- Embeddings: offline-trigrams
- Answers written by: offline mode (copies a sentence)
- Admissions fees hostel guide ur: read with tesseract
- Student handbook en: read with text layer

## Search

| Search | Questions | Right page first | Right page in top 6 | MRR |
|---|---|---|---|---|
| vector | All | 77% | 77% | 0.77 |
| vector | English question, English page | 100% | 100% | 1.00 |
| vector | Urdu question, Urdu page | 100% | 100% | 1.00 |
| vector | Question and page in different languages | 0% | 0% | 0.00 |
| keyword | All | 73% | 77% | 0.75 |
| keyword | English question, English page | 90% | 100% | 0.95 |
| keyword | Urdu question, Urdu page | 100% | 100% | 1.00 |
| keyword | Question and page in different languages | 0% | 0% | 0.00 |
| hybrid | All | 77% | 77% | 0.77 |
| hybrid | English question, English page | 100% | 100% | 1.00 |
| hybrid | Urdu question, Urdu page | 100% | 100% | 1.00 |
| hybrid | Question and page in different languages | 0% | 0% | 0.00 |

## Answers

| Questions | Count | Correct | Cites the right page | Answers in the right language |
|---|---|---|---|---|
| English question, English page | 10 | 60% | 90% | 100% |
| Urdu question, Urdu page | 10 | 100% | 100% | 100% |
| Question and page in different languages | 6 | 0% | 0% | 100% |
| Not in the documents | 4 | 75% | n/a | 100% |

## Wrong answers

- **en-01** What percentage of classes must I attend to sit the final exam?
  - I could not find this in the documents.
- **en-04** How much does it cost to get a final paper rechecked?
  - To have a final paper rechecked, apply to the Controller of Examinations within 7 days of the result. [1]
- **en-07** How much is the fee to freeze a semester?
  - A student may freeze a semester once in the degree. [1]
- **en-08** What GPA do I need to keep the merit scholarship?
  - Scholarships The merit scholarship covers 50 percent of the tuition fee for the top 3 students in each batch. [1]
- **x-01** What is the hostel rent per semester?
  - I could not find this in the documents.
- **x-02** Can I pay the semester fee in instalments?
  - I could not find this in the documents.
- **x-03** When can guests visit the hostel?
  - I could not find this in the documents.
- **x-04** لائبریری کی کتاب دیر سے واپس کرنے پر کتنا جرمانہ ہے؟
  - یہ معلومات دستاویزات میں نہیں ملیں۔
- **x-05** میرٹ اسکالرشپ کتنے فیصد ٹیوشن فیس دیتی ہے؟
  - فیس کی واپسی کلاسیں شروع ہونے کے پہلے 7 دنوں میں داخلہ منسوخ کروانے پر ٹیوشن فیس کا 100 فیصد واپس کیا جائے گا۔ [1]
- **x-06** حاضری کم از کم کتنے فیصد ہونی چاہیے؟
  - داخلے کی شرائط بی ایس پروگرام میں داخلے کے لیے انٹرمیڈیٹ میں کم از کم 60 فیصد نمبر لازمی ہیں۔ [1]
- **none-04** پی ایچ ڈی میں داخلے کی شرائط کیا ہیں؟
  - داخلے کی شرائط بی ایس پروگرام میں داخلے کے لیے انٹرمیڈیٹ میں کم از کم 60 فیصد نمبر لازمی ہیں۔ [1]
