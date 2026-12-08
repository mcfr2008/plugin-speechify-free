# 🔊 plugin-speechify-free

[ภาษาไทย](README.md) · **English**

### Type a text and get an announcement that reads numbers, dates and times correctly

Use it for the company's announcements, such as a meeting, a parcel that has arrived, or a fire.
It has **8 voices in Thai and English** and makes the sound on your own machine: **it sends no text to outside services**.

## 💡 What it helps with

Text-to-speech programs often read numbers and abbreviations wrong. This one **turns the text into the words to be read
first**, and then makes the sound in Thai or English.

| You type | It reads (in Thai) | Meaning |
| --- | --- | --- |
| เวลา 14:30 น. | เวลา สิบสี่นาฬิกาสามสิบนาที | at 14:30 |
| 1,250.50 บาท | หนึ่งพันสองร้อยห้าสิบบาทห้าสิบสตางค์ | 1,250.50 baht |
| 1 ธ.ค. 2569 | วันที่หนึ่ง ธันวาคม พุทธศักราชสองพันห้าร้อยหกสิบเก้า | 1 December 2026 |
| ทะเบียน 1กข 1234 | ทะเบียน หนึ่ง กอ ขอ หนึ่ง สอง สาม สี่ | a licence plate |

## 🗺️ How it works

```mermaid
flowchart LR
    A["📝 Text<br/>Meet at 14:30"] --> B["📖 Words to read<br/>Meet at two<br/>thirty PM"]
    B --> C["🗣️ Choose a voice<br/>for the language<br/>and situation"]
    C --> D(["🔊 Announcement<br/>MP3 file"])
```

Every voice of a language gets the same words, so numbers are read the same when you change the voice. (Only the Thai
polite ending changes: ครับ for a man's voice, ค่ะ for a woman's.)

## 👋 What do you want to do?

| I want to | Go to |
| --- | --- |
| 🎧 **Listen to the voices**, with no login or settings | [Try it in 3 steps](#try) |
| 📝 **Make an announcement** and save it as a file | [Make an announcement](#make) |
| ✏️ **Correct a word that is read wrong** | [Correct a word](#fix) |
| 🌏 **See the Thai and English voices** | [Languages and voices](#languages) |
| 🔇 **Find out why there is no sound** | [If there is no sound](#silent) |
| 🧩 **Use it from another program** | [Connect another program](#connect) |
| 🏢 **Use it for real** | [Before real use](#real) |

<a id="try"></a>

## ⚡ Try it in 3 steps

For a **Mac or Linux**, with **Git**, **Python 3.12** and at least **4 GB** of free space. (Not tried on Linux yet.)

**1. Download the program** (you need access to the repository). If you already have this folder, go to step 2.

```bash
git clone https://github.com/mcfr2008/plugin-speechify-free.git ~/plugin-speechify-free
```

✅ There is a `plugin-speechify-free` folder on your machine.

**2. Start it.** The first time, wait while it downloads the required voice files.

```bash
cd ~/plugin-speechify-free
./trial.sh
```

✅ The page **ลองเสียงประกาศ** ("Try announcement voices") opens by itself. If not, open <http://127.0.0.1:10211/page/>.

**3. Listen.** The page is in Thai. Press **ใส่ข้อความตัวอย่าง** ("Use the example text"), then **ฟังเสียง** ("Listen").

✅ You hear the announcement. If it doesn't play by itself, press play ▶.

To stop the program, go back to the Terminal and press `Ctrl+C`.

> [!WARNING]
> This is the **trial mode**. It works only on the machine where you start it, and needs no login.
> **Never let other machines reach it through a proxy or a tunnel.**

<a id="make"></a>

## 📝 Make an announcement

```mermaid
flowchart TD
    A["1 Choose a language<br/>and type the text"] --> B["2 Choose a situation<br/>and a voice"]
    B --> C{"3 Are the words<br/>right?"}
    C -- No --> D["Change the text<br/>or correct a word"]
    D --> C
    C -- Yes --> E["4 Listen"]
    E --> F{"Does it<br/>sound right?"}
    F -- Not yet --> G["Change the voice,<br/>speed or text"]
    G --> C
    F -- Yes --> H(["5 Save the sound"])
```

1. **Choose a language and type the text in it.** The program does not translate.
2. **Choose a situation** ("ใช้ในสถานการณ์"), such as a formal announcement ("ประกาศทางการ") or an emergency
   ("เหตุฉุกเฉิน"). If you don't choose a voice, the program does.
3. **Check "จะอ่านว่า"** ("Will be read as"). If a word is wrong, correct it before you make the sound.
4. **Press "ฟังเสียง"** ("Listen"). Change the speed with **ช้า / ปกติ / เร็ว** ("Slow / Normal / Fast") or the slider. The tone, pauses and volume are in "ปรับเสียง" ("Adjust the voice"). The browser remembers the speed, pauses and volume for each situation.
5. **Press "บันทึกไฟล์เสียง"** ("Save the sound"). ✅ You get a `.wav` file if there is a chime, more than one reading
   or English after the text. With none of these, you get an `.mp3` file.

**Before you listen, you can also choose:**

- **The chime and the number of readings** ("เสียงนำ" and "จำนวนรอบที่อ่าน"). The situation sets them, and you can
  change them. **The emergency sound can't replace the building's alarm system.**
- **English after the text** ("อ่านภาษาอังกฤษต่อ"). Write the English yourself: the program does not translate. If
  either text can't be read, no file is made.

Even when the words are right, the sound may not be. **Always listen to all of it before you use it.**

<a id="fix"></a>

## ✏️ Correct a word

Example: to have `SomSam` read as **ส้มซ่า** in Thai

1. Open the language's file in `speech_api/config/`, such as `lexicon.json` for Thai or `lexicon.en.json` for English.
2. Add a new line after the `{` on the first line: first the word as it is written, then how it is read. **Don't forget
   the `,` at the end.**

   ```json
     "SomSam": "ส้มซ่า",
   ```

3. Save the file, stop the program with `Ctrl+C`, and start it again with `./trial.sh`.

✅ When you type `เปิด SomSam` ("Open SomSam"), "จะอ่านว่า" shows `เปิด ส้มซ่า`.

- Each language writes its readings differently: see [how to write them](docs/customizing.md#correcting-a-word).
- For real use, keep the files in a folder of the company's own and set `Speech__ConfigDir`, instead of changing the
  program's files.
- **Never commit real people's names.**

<a id="languages"></a>

## 🌏 Languages and voices

| Language | Men | Women | Good to know |
| --- | :---: | :---: | --- |
| 🇹🇭 Thai | 1 | 3 | Has backup voices, but the man's backup is a woman's voice |
| 🇺🇸 English | 2 | 2 | American |

- **For English announcements, write Thai names in Latin letters**, such as `Somchai`.
- **How a name is read is a guess**: always listen before you use it.
- **Other languages are not supported.** The page and API accept Thai and English only. See [language limits](docs/languages.md).

<a id="silent"></a>

## 🔇 If there is no sound

```mermaid
flowchart TD
    A["Press Listen"] --> B{"Can the program<br/>make the sound?"}
    B -- Yes --> OK(["🔊 Sound"])
    B -- No --> C{"Is there a backup<br/>voice that works?<br/>(Thai only)"}
    C -- Yes --> OK
    C -- No --> D["The page says<br/>what to do"]
    D --> E{"Does the device<br/>have a voice for<br/>the language?"}
    E -- Yes --> F["You can listen with<br/>the browser's voice"]
    E -- No --> G["Follow the advice<br/>and try again"]
```

The page uses only **voices that the browser says are on the device**. It doesn't use voices that send the text over the
internet. Its messages are in Thai; the first two below are translated.

| Problem | What to do |
| --- | --- |
| **มีคำที่เสียงนี้อ่านไม่ได้** ("This voice can't read some words") | Write the words it shows in the letters of the chosen language. Thai can also have Latin letters without accents |
| **บริการอ่านข้อความนี้ไม่ได้** ("The service can't read this text") | Try again. If it still fails, tell the administrator |
| **ต้องมี Python 3.12 ก่อน** ("Python 3.12 is needed first") | Install Python 3.12 and open a new Terminal |
| **address already in use** | Another program is using port 10211. If it is this one, still running, go to its Terminal and press `Ctrl+C` |
| The voice files don't download | Check the internet connection and run `./trial.sh` again. Files that are already complete are not downloaded again |
| The sound is ready but you can't hear it | Press play ▶, then check the device's volume |

<a id="connect"></a>

## 🧩 Connect another program

Another program sends a text to this service's REST API and gets an MP3 back. Any programming language that can send an
HTTP request can use it.

```mermaid
sequenceDiagram
    participant P as 💻 Another program
    participant U as 🔑 Core.Users
    participant S as 🔊 Speech service
    P->>U: 1. Sign in
    U-->>P: Token (a temporary pass)
    P->>S: 2. Send the text with the token
    S->>U: 3. Ask if the session is still open
    U-->>S: Yes
    S-->>P: 4. Send the MP3
```

The picture shows every step working. Step 3 happens when `CoreUsers__BaseUrl` is set. The answer is remembered for a
minute, so it is not asked every time.

When the real service is running and you have a token, put it in place of `your-token-here` and try this:

```bash
TOKEN='your-token-here'
curl http://localhost:10211/api/v1/speech \
  -H "Authorization: Bearer $TOKEN" \
  --json '{"text":"ประชุมเวลา 14:30 น.","preset":"reminder"}' \
  -o announcement.mp3
```

The text says "Meeting at 14:30" in Thai.

✅ You get `announcement.mp3` and can play it. If it doesn't play, it may hold an error message: read it with
`cat announcement.mp3`.

- If the text **has people's names**, also send `"cache": false`, so that the service doesn't keep the sound. Normally it
  keeps it for up to 24 hours. Sound made on the page is never kept.
- **400 `SPEECH_UNREADABLE`** means that some words can't be read: `args.words` has them.
- **503** means that the service can't make the sound. The program that called it must decide what to do next.
- The page has a command to copy for what you have chosen, under "ข้อมูลสำหรับนักพัฒนา" ("For developers").

See the [API guide](docs/api.md).

<a id="real"></a>

## 🏢 Before real use

> [!IMPORTANT]
> For now, this is for **trying out**. Do everything below before you use it for real.

1. **Have a native speaker listen** to each language you will use, emergency announcements above all.
2. **Have someone who knows copyright check the licences** of the voices and the parts used. See
   [where the voices come from and what to check](docs/voice-engines.md).
3. **Show the credits** in [CREDITS.md](CREDITS.md) in the product. The list may not be complete.
4. **Test on the real server**: speed, memory and login. (Resource use has not yet been measured for this Free edition.)

Repository code is MIT-licensed ([LICENSE](LICENSE)). Separately downloaded voice models and datasets remain under their respective owners' terms.

See [how to install and set it up for real use](docs/running.md). **Never use `trial.sh` to run the real service**,
because that mode needs no login.

## 📍 What is done so far

| Part | Status |
| --- | --- |
| Turning text into the words to be read | ✅ Works |
| Thai and English sound, 8 voices | ✅ Works, but native speakers still need to listen |
| The page and the trial mode | ✅ Work |
| The chime, repeats and English after the text, on the page | ✅ Work |
| Signing in to the page with a company account | 🧪 A complete login with the real Core.Users has not been tested, and Keycloak is not supported yet |
| Too-Dee's TV reads announcements | ⏸️ On hold |
| Cloud voices, an announcement queue, chimes and two languages in a row for other programs, scheduling, a company voice and template announcements | 📅 Planned |

## ❓ Common questions

**Does it need the internet?**
Yes, to install it, update it and download the voice files. After that, the trial mode makes sound without the internet.

**Does the announcement text go outside?**
The program doesn't send it to outside services. If you use the service over a network, the text goes from your device to
the server where you run it.

**Can it translate?**
No. Prepare the text in the language you need first.

**What is a token?**
A temporary pass you get when you sign in. It shows that you may use the service. Never give it to anyone else.

## 📚 More documents

| Document | What it has |
| --- | --- |
| [Running it](docs/running.md) | How to run the real service, login, tests and the port |
| [API guide](docs/api.md) | How to call it, and its error messages |
| [Languages](docs/languages.md) | What each language can read, and its limits |
| [Customizing](docs/customizing.md) | How to change readings and voices, or add something new |
| [Where the voices come from](docs/voice-engines.md) | Their origin, licences, and why each was chosen or not |
| [Credits](CREDITS.md) | Who must be credited |
| [What the page is for](PRODUCT.md) | Who uses it, and the principles behind its design |
