# The Daily Dispatch - Django news application image
FROM python:3.13-slim

# Do not write .pyc files and send log output straight to the terminal.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# System libraries needed to build and run the mysqlclient driver.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential default-libmysqlclient-dev pkg-config \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install the dependencies first so this layer is cached between builds.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the project (the folder that contains manage.py).
COPY . .
RUN chmod +x docker-entrypoint.sh

# Defaults so that a single container works on its own, for example in
# the Docker playground: it uses a SQLite file instead of MariaDB.
# docker-compose.yml overrides these to use the MariaDB service, and any
# value can be changed with "docker run -e ..." or "--env-file .env".
ENV DEBUG=True \
    ALLOWED_HOSTS=* \
    DB_ENGINE=sqlite

EXPOSE 8000

# Apply the migrations, then start the web server on all interfaces.
ENTRYPOINT ["./docker-entrypoint.sh"]
