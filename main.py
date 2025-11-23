# main.py
import os
import pandas as pd
from influxdb_client import InfluxDBClient
from datetime import datetime
import subprocess
import json

# --- CONFIG (use env/secrets) ---
INFLUX_URL = os.environ.get("INFLUX_URL", "https://us-east-1-1.aws.cloud2.influxdata.com")
INFLUX_TOKEN = os.environ["INFLUXDB_TOKEN"]         # set as GitHub secret
INFLUX_ORG = os.environ.get("INFLUX_ORG", "fc3351168b218b8e")
INFLUX_BUCKET = os.environ.get("INFLUX_BUCKET", "PVENSAM")

KAGGLE_USERNAME = os.environ["KAGGLE_USERNAME"]     # set as GitHub secret
KAGGLE_KEY = os.environ["KAGGLE_KEY"]               # set as GitHub secret

CSV_FILENAME = "influx_data.csv"

def query_influx(range_str="-1h"):
    client = InfluxDBClient(url=INFLUX_URL, token=INFLUX_TOKEN, org=INFLUX_ORG)
    query_api = client.query_api()

    flux = f'''
from(bucket: "{INFLUX_BUCKET}")
  |> range(start: {range_str})
  |> pivot(rowKey:["_time"], columnKey:["_field"], valueColumn:"_value")
'''
    tables = query_api.query(flux)
    rows = []
    for table in tables:
        for record in table.records:
            rows.append(record.values)

    if not rows:
        return pd.DataFrame()

    df = pd.DataFrame(rows)
    # normalize timestamp column
    if "_time" in df.columns:
        df["time"] = pd.to_datetime(df["_time"]).dt.tz_convert(None).dt.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    drop_cols = ["result", "table", "_start", "_stop", "_time"]
    df = df.drop(columns=[c for c in drop_cols if c in df.columns], errors="ignore")
    # reorder to put time first if exists
    if "time" in df.columns:
        cols = ["time"] + [c for c in df.columns if c != "time"]
        df = df[cols]
    return df

def save_csv(df):
    df.to_csv(CSV_FILENAME, index=False)
    print(f"Saved {len(df)} rows to {CSV_FILENAME}")

def push_kaggle():
    # write kaggle.json
    kaggle_json = {"username": KAGGLE_USERNAME, "key": KAGGLE_KEY}
    with open("kaggle.json", "w") as f:
        json.dump(kaggle_json, f)
    os.environ["KAGGLE_CONFIG_DIR"] = os.getcwd()

    # Ensure dataset structure: the CSV is at repo root
    cmd = [
        "kaggle", "datasets", "version",
        "-p", ".",
        "-m", f"Auto update {datetime.utcnow().isoformat()}",
        "--dir-mode", "zip"
    ]
    print("Running:", " ".join(cmd))
    subprocess.run(cmd, check=True)

def main():
    df = query_influx(range_str=os.environ.get("QUERY_RANGE", "-1h"))
    if df.empty:
        print("No data to push.")
        return
    save_csv(df)
    push_kaggle()

if __name__ == "__main__":
    main()
