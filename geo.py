import datetime
import gzip
import logging
import os
import shutil
import urllib.request

import maxminddb

logger = logging.getLogger(__name__)

DB_CANDIDATES = ("GeoLite2-City.mmdb", "dbip-city-lite.mmdb")
DOWNLOAD_NAME = "dbip-city-lite.mmdb"
DOWNLOAD_URL = "https://download.db-ip.com/free/dbip-city-lite-{month}.mmdb.gz"


def find_or_download_db(explicit_path: str | None) -> str:
    if explicit_path:
        return explicit_path
    for candidate in DB_CANDIDATES:
        if os.path.exists(candidate):
            return candidate
    download_db(DOWNLOAD_NAME)
    return DOWNLOAD_NAME


def download_db(destination: str) -> None:
    today = datetime.date.today().replace(day=1)
    months = [today, (today - datetime.timedelta(days=1)).replace(day=1)]
    for month in months:
        url = DOWNLOAD_URL.format(month=month.strftime("%Y-%m"))
        logger.info("downloading free IP location database (DB-IP Lite, CC BY 4.0): %s", url)
        try:
            with urllib.request.urlopen(url, timeout=60) as response, open(destination + ".part", "wb") as out:
                shutil.copyfileobj(gzip.GzipFile(fileobj=response), out)
        except OSError as error:
            logger.warning("download failed: %s", error)
            continue
        os.replace(destination + ".part", destination)
        return
    raise SystemExit("could not download an IP location database, pass one with --geoip")


def geolocate(reader: maxminddb.Reader, ip: str) -> dict[str, object] | None:
    try:
        record = reader.get(ip)
    except ValueError:
        return None
    if not record:
        return None
    location = record.get("location") or {}
    if location.get("latitude") is None or location.get("longitude") is None:
        return None
    return {
        "lat": location["latitude"],
        "lng": location["longitude"],
        "city": (record.get("city") or {}).get("names", {}).get("en"),
        "country": (record.get("country") or {}).get("iso_code"),
    }
