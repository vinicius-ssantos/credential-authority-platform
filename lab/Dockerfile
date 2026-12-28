FROM python:3.13-alpine@sha256:2dafa4c95926379dcc636436837cce19e084c7c42cf65f141e011529febca06e
# Wheels are downloaded by run.py and verified against requirements.txt hashes.
COPY requirements.txt /tmp/requirements.txt
COPY .wheels /tmp/wheels
RUN pip install --no-cache-dir --no-index --find-links /tmp/wheels --require-hashes -r /tmp/requirements.txt \
 && rm -rf /tmp/wheels \
 && adduser -D -H -u 10001 cap \
 && for d in registry client broker provider operator state audit control admin adminkey ledger; do install -d -o cap -m 0700 /vol/$d; done
COPY cap /app/cap
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
USER cap
