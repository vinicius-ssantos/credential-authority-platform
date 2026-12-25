FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
# Wheels are downloaded by run.py and verified against requirements.txt hashes.
COPY requirements.txt /tmp/requirements.txt
COPY .wheels /tmp/wheels
RUN pip install --no-cache-dir --no-index --find-links /tmp/wheels --require-hashes -r /tmp/requirements.txt \
 && rm -rf /tmp/wheels \
 && useradd --uid 10001 --no-create-home cap \
 && for d in registry client broker provider operator state audit control admin adminkey ledger; do install -d -o cap -m 0700 /vol/$d; done
COPY cap /app/cap
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
USER cap
