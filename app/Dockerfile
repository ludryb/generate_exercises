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

# Каталоги данных (кэш моделей)
ENV GENSIM_DATA_DIR=/app/gensim_data
ENV STANZA_RESOURCES_DIR=/app/stanza_data
ENV NLTK_DATA=/app/nltk_data

RUN mkdir -p "$GENSIM_DATA_DIR" "$STANZA_RESOURCES_DIR" "$NLTK_DATA"

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# gensim
# RUN pip install gensim
# en_core_web_trf.load()
RUN python -m spacy download en_core_web_trf
# # stanza.download('en')
# RUN pip install stanza
RUN python - <<'PY'
import os, stanza
stanza.download(
    "en",
    model_dir=os.environ["STANZA_RESOURCES_DIR"],
    processors="tokenize,pos,lemma",
    verbose=False
)
PY
# # nltk.download('wordnet')
RUN python - <<'PY'
import nltk
nltk.download("wordnet", download_dir="/app/nltk_data", quiet=True, raise_on_error=True)
PY

# # api.load('glove-wiki-gigaword-100')
# # RUN python -c "import os; os.environ['GENSIM_DATA_DIR'] = os.getenv('GENSIM_DATA_DIR'); \
# # import gensim.downloader as api; api.load('glove-wiki-gigaword-100', return_path=True)"
RUN python - <<'PY'
import os
os.environ["GENSIM_DATA_DIR"] = os.environ["GENSIM_DATA_DIR"]
import gensim.downloader as api
api.load("glove-wiki-gigaword-100", return_path=True)
PY



COPY . /app 
RUN chmod +x /app/entrypoint.sh

EXPOSE 8080

COPY . /app

ENTRYPOINT ["/app/entrypoint.sh"]

