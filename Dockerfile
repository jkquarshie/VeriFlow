# ──────────────────────────────────────────────────────────────────────────────
# VeriFlow — Reproducible Container Environment
# ──────────────────────────────────────────────────────────────────────────────
FROM python:3.11-slim

ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1

# Install system utilities, R, Pandoc, WeasyPrint dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    git \
    make \
    pandoc \
    r-base \
    libpango-1.0-0 \
    libharfbuzz0b \
    libpangoft2-1.0-0 \
    libffi-dev \
    shared-mime-info \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

# Install Python requirements
COPY requirements.txt requirements-optional.txt /workspace/
RUN pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir -r requirements-optional.txt

# Install R requirements if available
COPY requirements-R.txt /workspace/
RUN Rscript -e "if (file.exists('requirements-R.txt')) { pkgs <- readLines('requirements-R.txt'); pkgs <- pkgs[!grepl('^#', pkgs) & nzchar(pkgs)]; if (length(pkgs)) install.packages(pkgs, repos='https://cloud.r-project.org') }"

COPY . /workspace/

CMD ["make", "doctor"]
