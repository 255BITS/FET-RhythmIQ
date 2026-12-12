# Use an official Python runtime as a parent image
FROM python:3.12.16-slim-trixie AS trusted

# Patch trust before pip, Git, or SDK downloads (eMudhra incident, 2026-10-20).
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && sed -i \
        -e 's|^mozilla/emSign_ECC_Root_CA_-_G3.crt|!&|' \
        -e 's|^mozilla/Comodo_AAA_Services_root.crt|!&|' \
        /etc/ca-certificates.conf \
    && update-ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# PIP_CERT replaces pip's vendored trust, including on legacy Python 3.9.
ENV PIP_CERT=/etc/ssl/certs/ca-certificates.crt \
    SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt \
    GRPC_DEFAULT_SSL_ROOTS_FILE_PATH=/etc/ssl/certs/ca-certificates.crt

FROM trusted AS sodium
WORKDIR /build
RUN apt-get update && apt-get install -y --no-install-recommends gcc make libc6-dev libffi-dev
COPY agent/build_pynacl.py agent/build-requirements.txt ./
RUN python -m pip install --no-cache-dir -r build-requirements.txt \
    && python build_pynacl.py /wheels

FROM trusted
# Set environment variables for Python and Quart
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Set working directory
WORKDIR /app

# Copy the requirements file and install dependencies
COPY agent/requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
RUN --mount=type=bind,from=sodium,source=/wheels,target=/wheels \
    python -m pip install --no-cache-dir --find-links=/wheels -r requirements.txt \
    && python -m pip check

# Copy the rest of the agent application code
COPY agent/ .
COPY common /common

# Expose the port your Quart app will run on
EXPOSE 8258

# Set the command to run the agent
CMD ["python", "agent.py", "--host", "0.0.0.0"]
