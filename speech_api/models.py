"""The voice models that are downloaded: fixed versions, each file checked by its SHA-256.

Run `python -m speech_api.models` once. The service itself never downloads anything.
"""

import hashlib
import sys
from dataclasses import dataclass
from pathlib import Path

import httpx

from .settings import PathSettings

_MAKHAM = (
    "https://huggingface.co/pythainlp/MakHamTTS/resolve/cd812941e8848bffe0dcc9182720ba7cc8ddd13e/fastthaig2p_model/"
)
_SOM = "https://github.com/awslabs/FastThaiG2P/releases/download/v0.3.0/"
_KOKORO = (
    "https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX/resolve/1939ad2a8e416c0acfeecc08a694d14ef25f2231/"
)
_CONFIG_SHA256 = "ea8e1a52dd433e27d953255d2bf340fc754ec62a60686d112136c4eee603709f"


@dataclass(frozen=True)
class ModelFile:
    url: str
    sha256: str

    @property
    def name(self) -> str:
        return self.url.rsplit("/", 1)[1]


MODELS: dict[str, tuple[ModelFile, ...]] = {
    "makham": (
        ModelFile(_MAKHAM + "kokoro_thai.onnx", "0a685969a58095c891202fcaba6e73dc35817d484c1a363ee2b643fced2a763a"),
        ModelFile(_MAKHAM + "newvoice_male.npy", "37af72271db5f3c96bb9c60e5b5dd667099a804880d990b2ef288ed0d620849d"),
        ModelFile(_MAKHAM + "newvoice_female.npy", "e82de172d19e05687acb592fc72c6dfff45b8e07230ce4cedb1dee76ad32ee2c"),
        ModelFile(_MAKHAM + "config.json", _CONFIG_SHA256),
    ),
    "som": (
        ModelFile(_SOM + "kokoro_thai.onnx", "a41a5ea020919e47df03226aebe72a64833bc666dfd6eeca6744d8c248270038"),
        ModelFile(_SOM + "thai_som.npy", "bdec2300889bd5db59c81a4f0e1604c78124abf6096d6e84d4db1bbeef122240"),
        ModelFile(_SOM + "config.json", _CONFIG_SHA256),
    ),
    "kokoro": (
        ModelFile(_KOKORO + "onnx/model.onnx", "8fbea51ea711f2af382e88c833d9e288c6dc82ce5e98421ea61c058ce21a34cb"),
        ModelFile(_KOKORO + "tokenizer.json", "77a02c8e164413299b4b4c403b14f8e0e1c1b727db4d46a09d6327b861060a34"),
        ModelFile(_KOKORO + "voices/af_heart.bin", "d583ccff3cdca2f7fae535cb998ac07e9fcb90f09737b9a41fa2734ec44a8f0b"),
        ModelFile(_KOKORO + "voices/af_bella.bin", "f69d836209b78eb8c66e75e3cda491e26ea838a3674257e9d4e5703cbaf55c8b"),
        ModelFile(_KOKORO + "voices/am_michael.bin", "1d1f21dd8da39c30705cd4c75d039d265e9bc4a2a93ed09bc9e1b1225eb95ba1"),
        ModelFile(_KOKORO + "voices/am_fenrir.bin", "c27989f741f7ee34d273a39d8a595cc0837d35f5ced9a29b7cc162614616df43"),
    ),
}


class ModelError(Exception):
    pass


def _sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def checked_folder(models_dir: Path, engine: str) -> Path:
    """The engine's folder, once every file in it is there and is the one that was checked."""
    folder = models_dir / engine
    for file in MODELS[engine]:
        path = folder / file.name
        if not path.is_file():
            raise ModelError(f"{path} is missing: run `python -m speech_api.models`")
        if _sha256(path) != file.sha256:
            raise ModelError(f"{path} is not the expected file: delete it and run `python -m speech_api.models`")
    return folder


def download(models_dir: Path, client: httpx.Client) -> None:
    for engine, files in MODELS.items():
        folder = models_dir / engine
        folder.mkdir(parents=True, exist_ok=True)
        for file in files:
            path = folder / file.name
            if path.is_file() and _sha256(path) == file.sha256:
                print(f"{engine}/{file.name}: already here")
                continue
            print(f"{engine}/{file.name}: downloading")
            part = path.with_name(path.name + ".part")
            try:
                with client.stream("GET", file.url) as response, part.open("wb") as out:
                    response.raise_for_status()
                    for block in response.iter_bytes():
                        out.write(block)
                if _sha256(part) != file.sha256:
                    raise ModelError(f"{engine}/{file.name} is not the expected file; it was not kept")
                part.replace(path)
            finally:
                part.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        with httpx.Client(follow_redirects=True, timeout=60) as http:
            download(PathSettings().models_dir, http)
    except (ModelError, httpx.HTTPError) as error:
        sys.exit(f"Not finished: {error}")
