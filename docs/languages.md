# Supported languages

The service supports Thai and English only. Its API rejects other language tags; the browser's voice selector lists only
the voices installed with this project. Nothing is translated. **Have a native speaker listen before real use, especially
for emergency announcements.**

| Language | Voices | If its engine fails |
| --- | --- | --- |
| Thai (`th-TH`) | 1 man, 3 women | another Thai engine |
| English (`en-US`, `en-GB`) | 2 men, 2 women, American | 503 |

Slash dates are day first (`01/12/2026` is 1 December). A Buddhist Era year is read as a Gregorian year in English. In
Thai, the preset decides how a Gregorian year is read.

## Thai

- Formal times (`14:30 น.`), licence plates, phone numbers and codes are read out, and ๆ repeats the word before it.
- A flight number after เที่ยวบิน is read digit by digit, with or without its space (`FD 3437`, `9C 8899`), in capitals.
- Not read yet: the `/` in `99/1`, `ครั้งที่ 3/2569` and `บาท/เดือน`, and short dates such as `1/12/69`.

## English

- AM or PM is added to a 24-hour time only when it is certain (`14:30`, `09:00`), not to `9:00` or `10:30`.
- A word that is not in misaki's dictionary may be read as a Thai name when it splits into Thai syllables (Suthep,
  Chiang Mai), and otherwise by English rules. **This is a guess: listen to the names you use.**
- A flight number after "flight" is read digit by digit, with or without its space (`Flight FD 3437`), in capitals.
- A capital A is the letter ("ay", as in A4), except as the article where a sentence starts.
- `en-GB` uses the same American voices. "May 5 people" is read as a date.
