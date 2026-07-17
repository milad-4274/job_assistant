FROM texlive/texlive:latest
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-pip && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml ./
COPY app ./app
RUN python3 -m pip install --no-cache-dir --break-system-packages .
EXPOSE 8000
CMD ["python3", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
