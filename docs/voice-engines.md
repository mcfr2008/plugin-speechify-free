# Voice-engine notes

This Free edition includes local Thai and English voices. These notes are about their sources, not legal advice. Model
weights are downloaded from upstream and are not included in this repository; `speech_api/models.py` pins each file and
checks its SHA-256. The repository code is MIT-licensed; that licence does not cover separately downloaded models or
datasets.

| Voices | Engine | Notes |
| --- | --- | --- |
| Thai male/female and the small fallback | MakHamTTS / PyThaiTTS | The model project states Apache-2.0; its dataset states CC BY 4.0. |
| Thai female voice | Som / FastThaiG2P | Its training data is described as generated with OmniVoice. |
| Four English voices | Kokoro | Upstream voice data includes Koniwa (`tnc`) and SIWIS; see [CREDITS.md](../CREDITS.md). |

## Thai model licence question

The current [OmniVoice model card](https://huggingface.co/k2-fsa/OmniVoice) states CC-BY-NC, citing constraints from
its training data. The MakHamTTS dataset notes that it was generated with OmniVoice weights that were Apache-2.0 at the
time. The available record does not settle whether that earlier licence covered the training data.

Because this question may affect use of the Thai voices, have a qualified person review the current upstream terms before
real or commercial use. Public availability of this source repository does not grant rights to the separately downloaded
models or datasets.
