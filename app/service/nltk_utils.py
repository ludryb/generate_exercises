import os
import logging
import shutil
import zipfile
from pathlib import Path

import nltk
import nltk.data

logger = logging.getLogger(__name__)

DEFAULT_NLTK_DATA = os.getenv("NLTK_DATA", "/usr/share/nltk_data")
_BUNDLED = Path(__file__).resolve().parent.parent / "nltk_data" / "corpora"


def ensure_wordnet(
    data_dir: str | None = None,
    *,
    raise_on_error: bool = True,
    copy_bundled: bool = False,
) -> None:
    data_dir = data_dir or DEFAULT_NLTK_DATA

    # если путь не writable
    try:
        os.makedirs(data_dir, exist_ok=True)
    except OSError as exc:
        msg = f"NLTK_DATA path is not writable: {data_dir} ({exc})"
        if raise_on_error:
            raise RuntimeError(msg) from exc
        logger.warning(msg)
        return

    os.environ.setdefault("NLTK_DATA", data_dir)

    if data_dir not in nltk.data.path:
        nltk.data.path.insert(0, data_dir)

    corpora_dir = Path(data_dir) / "corpora"
    corpora_dir.mkdir(parents=True, exist_ok=True)

    def has_wordnet() -> bool:
        try:
            nltk.data.find("corpora/wordnet")
            return True
        except (LookupError, zipfile.BadZipFile):
            return False

    def extract_if_needed() -> None:
        """Если есть wordnet.zip, но нет corpora/wordnet — распаковать."""
        dst_dir = corpora_dir / "wordnet"
        zip_path = corpora_dir / "wordnet.zip"
        if dst_dir.exists():
            return
        if zip_path.exists() and zip_path.stat().st_size > 0:
            dst_dir.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(zip_path, "r") as zf:
                zf.extractall(dst_dir)

    def purge_corrupted() -> None:
        shutil.rmtree(corpora_dir / "wordnet", ignore_errors=True)
        for z in (corpora_dir / "wordnet.zip", Path(data_dir) / "wordnet.zip"):
            try:
                if z.exists() and z.stat().st_size == 0:
                    z.unlink()
            except FileNotFoundError:
                pass

    def restore_from_bundle() -> None:
        src_dir = _BUNDLED / "wordnet"
        src_zip = _BUNDLED / "wordnet.zip"
        dst_dir = corpora_dir / "wordnet"
        dst_zip = corpora_dir / "wordnet.zip"

        if dst_dir.exists():
            return
        if src_dir.exists():
            shutil.copytree(src_dir, dst_dir, dirs_exist_ok=True)
            return
        if src_zip.exists() and not dst_zip.exists():
            shutil.copy2(src_zip, dst_zip)

    # 1) если уже есть — ок
    if has_wordnet():
        return

    # 2) если есть zip — распаковать
    extract_if_needed()
    if has_wordnet():
        return

    # 3) чистим битое
    purge_corrupted()

    # 4) восстановить из bundle
    if copy_bundled:
        restore_from_bundle()
        extract_if_needed()
        if has_wordnet():
            return

    if not has_wordnet():
        msg = f"NLTK wordnet still missing in {data_dir} (nltk.data.path={nltk.data.path})"
        if raise_on_error:
            raise RuntimeError(msg)
        logger.warning("%s; continuing without it", msg)
