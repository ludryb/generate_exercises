FROM python:3.10-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    openssl \
    postgresql-client \
    build-essential \
    python3-dev \
    libffi-dev \
    libssl-dev \
    && update-ca-certificates \
    && rm -rf /var/lib/apt/lists/*


COPY requirements.txt /app/

# не в /app чтобы bind mount не затирал
ENV GENSIM_DATA_DIR=/usr/share/gensim_data
ENV STANZA_RESOURCES_DIR=/usr/share/stanza_data
ENV NLTK_DATA=/usr/share/nltk_data

RUN mkdir -p "$GENSIM_DATA_DIR" "$STANZA_RESOURCES_DIR" "$NLTK_DATA"

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# spacy
RUN python -m spacy download en_core_web_trf

# stanza
RUN python - <<'PY'
import os, stanza
stanza.download(
    "en",
    model_dir=os.environ["STANZA_RESOURCES_DIR"],
    processors="tokenize,pos,lemma",
    verbose=False
)
PY

# NLTK wordnet download + extract
RUN python - <<'PY'
import os, nltk, zipfile
from pathlib import Path

d = os.environ["NLTK_DATA"]
nltk.download("wordnet", download_dir=d, quiet=True)
nltk.download("cmudict", download_dir=d, quiet=True)

corpora = Path(d) / "corpora"
zip_path = corpora / "wordnet.zip"
dst = corpora / "wordnet"
dst.mkdir(parents=True, exist_ok=True)

if not zip_path.exists():
    raise RuntimeError(f"wordnet.zip not found at {zip_path}")

with zipfile.ZipFile(zip_path, "r") as zf:
    zf.extractall(dst)

import nltk.data
if d not in nltk.data.path:
    nltk.data.path.insert(0, d)
nltk.data.find("corpora/wordnet")
print("WordNet ready:", dst.exists())
PY

# gensim glove 
RUN python - <<'PY'
import os
os.environ["GENSIM_DATA_DIR"] = os.environ["GENSIM_DATA_DIR"]
import gensim.downloader as api
api.load("glove-wiki-gigaword-100", return_path=True)
PY



COPY . /app 
RUN chmod +x /app/entrypoint.sh

EXPOSE 8080

# COPY . /app

ENTRYPOINT ["/app/entrypoint.sh"]
