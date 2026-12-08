# Calling the service

| Endpoint | Answers |
| --- | --- |
| `POST /api/v1/speech` `{ text, preset?, overrides?, cache? }` | MP3, sent as it is made |
| `POST /api/v1/speech/normalize` `{ text, language?, preset?, overrides? }` | `{ spoken }`: the words that will be read |
| `GET /api/v1/speech/presets`, `GET /api/v1/speech/voices` | what can be chosen |
| `GET /health/live`, `GET /health/ready` | status and `version`, no login |
| `GET /page/` | the page for trying texts and voices; its data needs a login |

Send the body as `application/json`: with `curl`, use `--json` and not `-d` alone.

```bash
curl http://localhost:10211/api/v1/speech/normalize -H "Authorization: Bearer $TOKEN" \
  --json '{"text":"ประชุมวันที่ 1 ธ.ค. 2026 เวลา 14:30 น.","preset":"formal-announcement"}'
# {"spoken":"ประชุมวันที่หนึ่ง ธันวาคม พุทธศักราชสองพันห้าร้อยหกสิบเก้า เวลา สิบสี่นาฬิกาสามสิบนาทีครับ"}
```

## Choosing the voice and how it speaks

- **`preset`** is the situation (`read-aloud` when left out). `overrides` changes single values for one call: `language`,
  `voice`, `tone`, `rate`, `pitch`, `volume`, `sentencePauseMs`, `chime` and `repeat`.
- **English**: send `"overrides": {"language": "en-US"}` (or `en-GB`). An English voice is chosen, of the preset's gender
  where there is one. Choosing a voice also chooses its language, unless the call gives one.
- **A changed tone** brings its own speed and pause, unless the call sets them. A preset's speed already includes its
  tone: `formal-announcement` stays 0.9.
- **`Speech-Not-Applied`** lists what is not in the sound: `pitch` (these engines can't), `chime` and `repeat` (the
  player's, part 6), and `thenLanguage` (part 8, so the `bilingual` preset reads one language for now).
  **The page adds its own** chime, repeats and English in the browser. A program gets only the voice, so a player that
  adds a chime does not play it twice.

## When something can't speak

- Each voice has its engines in order in `voices.json`. When one fails, or makes no sound or far too much, the next goes
  on, even in the middle. Only the Thai voices have a second engine.
- If no engine can speak, the answer is **503 `SPEECH_UNAVAILABLE`**: the caller should speak
  `/normalize`'s text with the browser's voice. **Use only a voice on the device** (`localService`), as the page does:
  the others send the text over the internet. No voice ever reads another language's request.
- Only Thai and English language tags are accepted. Another language tag is a **400 `VALIDATION_FAILED`**, not a
  request to use a browser voice.
- **A word that can't be read makes the whole answer 400 `SPEECH_UNREADABLE`** in every language, before any sound, so
  that no word is left out. `args.words` has the words. Write them another way: Thai reads Thai letters and Latin ones
  without accents; English announcements with Thai names should use Latin letters. The browser's voice may leave the same
  words out. Until 0.7.1 this was a 503, and the Thai voices left the words out.
- If every engine fails after the sound has started, the connection breaks off.
- `Speech-Engine` and `Speech-Voice` name the first voice. `th-male-1` falls back to a woman's voice, and ครับ becomes ค่ะ
  unless the change comes in the middle.

## What is kept

Sound is kept for 24 hours (`Speech__CacheHours`), in files that only the service's user can read. The service can't tell
whether a text has people's names: **send `"cache": false` when it does**, and nothing is stored. The page always does.
The text is never written to the log.

## Errors and login

- Errors are ProblemDetails with a `code`. An unknown field is an error, so a misspelt setting is never ignored.
- The login is Core.Users' token. The TV's token (`tv-display`) reaches `/speech` and `/normalize` only. The door
  screen's (`room-display`) reaches nothing until it has something to call: add it to `@screens_allowed`.
- With `politeParticle`, a last ครับ, ค่ะ or คะ that doesn't fit the voice is changed. `/normalize` shows the result.
- `preset` and `overrides` also affect `/normalize`: the year's era and ครับ or ค่ะ depend on them.
