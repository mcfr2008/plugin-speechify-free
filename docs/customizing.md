# Changing readings, presets and voices

The built-in files are in `speech_api/config/`. To use your own, put any of them in a folder and set `Speech__ConfigDir`.
**Your file replaces the whole built-in one**, so start from a copy. A wrong file stops the start. Restart the service
after a change.

| File | What it has |
| --- | --- |
| `lexicon.json` | Thai words and how they are read |
| `lexicon.en.json` | English words and how they are read |
| `presets.json` | the situations and their values |
| `voices.json` | the voices, each with its engines in the order they are tried |

## Correcting a word

Each entry is `"written": "read"`. Check it on the page before it is used. A Latin word matches only as a whole word, in
any case. **Any other word also matches inside longer ones**, so write it in full. Never commit real people's names (ADR
0033).

| Language | Write the reading as | Example |
| --- | --- | --- |
| Thai | Thai letters | `"ThingTag": "ทิงแท็ก"` |
| English | Latin letters, spelled the way it sounds | `"Doc-Dee": "Doc Dee"` |

## Voices and presets

- The engines are `makham`, `som` and `makham-small` (Thai), and `kokoro` (English). Each reads one language. A voice with no `engines` is left to the browser, and
  the page does not offer it.
- The page shows a new preset or voice by its own name. Its Thai words are in `speech_api/web/labels.js`.

## For developers

| What | Where |
| --- | --- |
| A reading rule | `speech_api/normalizer/<language>.py`. Add its "text -> spoken" case to `tests/test_<language>.py` first. The order of the rules is in `normalizer/__init__.py` |
| An engine (a language, a cloud) | a class like those in `speech_api/providers/`, added to `ENGINES` in its `__init__.py` and used in `voices.json`. Its downloaded files go into `models.py`, each with its SHA-256 |
| The page | `speech_api/web/`: plain HTML, CSS and JavaScript, with no build step. It may use only its own files: no inline script or style |
| Tabler and Sarabun | `speech_api/web/lib/`, copied from ecosystem-logistic's `Shared.Web` (Tabler 1.7.0). The icons in `index.html` are from Tabler Icons 3.49.0 |

When a change to the code alters an engine's sound, raise the number at the end of its `version`, so that the old sound is
not used from the cache.
