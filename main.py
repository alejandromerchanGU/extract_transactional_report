import sys

import pandas as pd
import json


from aws_client_manager import AWSClientManager
from io import BytesIO
import os

def build_transactional_report_df(original_df, columns_spect):
    out = original_df[list(columns_spect.keys())].copy()

    for col, dtype in columns_spect.items():
        dt = str(dtype).lower()
        if dt in {"datetime", "datetime64[ns]", "timestamp"}:
            out[col] = pd.to_datetime(out[col], errors="coerce")
        elif dt in {"datetime64[ns, utc]", "datetime64[ns, utc]"}:
            out[col] = pd.to_datetime(out[col], errors="coerce", utc=True)
        else:
            out[col] = out[col].astype(dtype, errors="ignore")

    return out


def rename_columns(transactional_df):
    output = transactional_df.rename(columns={
        "Charge date":"charge_date",
        "Donation amount (sender currency)":"donation_amount",
        "Donation estimate (recipient currency)":"donation_estimate",
        "Email address":"email",
        "First name":"first_name",
        "Permalink":"permalink_url",
        "Last name":"last_name",
        "Matching donation":"is_matching_donation",
        "Sender currency":"sender_currency",
        "Payment processor":"payment_processor",
        "Challenge ID":"challenge_id",
        "Recipient currency":"payout_currency",
        "Charge action type":"charge_action_type",
        "Charity ID":"charity_id",
        "Charge time":"charge_time",
        "Campaign owner name":"fundraiser_owner_name",
        "Fundraiser title":"fundraiser_title",
        "Fundraiser type":"fundraiser_type",
        "Payment ID":"payment_id",
        "Source name":"source_name",
        "Donor PSID":"donor_psid",
        "PayPal Transaction ID":"paypal_transaction_id",
        "Campaign Owner PSID":"campaign_owner_psid",
        "Campaign ID":"fundraiser_id"
    })
    return output

def validate_charge_action_type(transactional_df: pd.DataFrame) -> pd.DataFrame:
    if "charge_action_type" not in transactional_df.columns or \
            "donation_amount" not in transactional_df.columns or \
            "donation_estimate" not in transactional_df.columns:
        raise KeyError("required columns 'charge_action_type', 'donation_amount' y 'donation_estimate'.")

    mask = (transactional_df["charge_action_type"] == "C") | (transactional_df["charge_action_type"] == "R")

    count_updates = mask.sum()
    if count_updates > 0:
        print(f"[validate_charge_action_type] Updating {count_updates} rows: "
              f"donation_amount <- donation_estimate where charge_action_type == 'C' or == 'R'")

    transactional_df.loc[mask, "donation_amount"] = transactional_df.loc[mask, "donation_estimate"]

    return transactional_df


def make_transformations(transactional_df):
    transactional_df["donation_amount"] = (transactional_df["donation_amount"] * 100).astype(int)
    transactional_df["donor_psid"] = transactional_df["donor_psid"].str.replace(r"\.0$", "", regex=True)
    transactional_df["fundraiser_id"] = transactional_df["fundraiser_id"].str.replace(r"\.0$", "", regex=True)
    transactional_df["paypal_transaction_id"] = transactional_df["paypal_transaction_id"].str.replace(r"\.0$", "", regex=True)
    return transactional_df

def build_json_from_df(df: pd.DataFrame) -> dict:
    records = []

    for _, row in df.iterrows():
        record = {
            "campaign_owner_psid": row.get("campaign_owner_psid") if pd.notna(row.get("campaign_owner_psid")) else None,
            "charge_action_type": row.get("charge_action_type") if pd.notna(row.get("charge_action_type")) else None,
            "charge_date": row.get("charge_date") if pd.notna(row.get("charge_date")) else None,
            "charge_time": row.get("charge_time") if pd.notna(row.get("charge_time")) else None,
            "charity_id": row.get("charity_id") if pd.notna(row.get("charity_id")) else None,
            "donation_amount": row.get("donation_amount") if pd.notna(row.get("donation_amount")) else None,
            "donation_estimate": row.get("donation_estimate") if pd.notna(row.get("donation_estimate")) else None,
            # "donation_amount_in_sender_currency": row.get("donation_amount") if pd.notna(row.get("donation_amount")) else None,
            "donor_psid": row.get("donor_psid") if pd.notna(row.get("donor_psid")) else None,
            "email": row.get("email") if pd.notna(row.get("email")) else None,
            "first_name": row.get("first_name") if pd.notna(row.get("first_name")) else None,
            "fundraiser_id": row.get("fundraiser_id") if pd.notna(row.get("fundraiser_id")) else None,
            "fundraiser_owner_name": row.get("fundraiser_owner_name") if pd.notna(row.get("fundraiser_owner_name")) else None,
            "fundraiser_title": row.get("fundraiser_title") if pd.notna(row.get("fundraiser_title")) else None,
            "fundraiser_type": row.get("fundraiser_type") if pd.notna(row.get("fundraiser_type")) else None,
            # "gift_aid": False,
            # "id": row.get("payment_id") if pd.notna(row.get("payment_id")) else None,
            "is_matching_donation": bool(row.get("is_matching_donation")) if pd.notna(row.get("is_matching_donation")) else None,
            "last_name": row.get("last_name") if pd.notna(row.get("last_name")) else None,
            # "linked_fundraiser_id": row.get("fundraiser_id") if pd.notna(row.get("fundraiser_id")) else None,
            "payment_id": row.get("payment_id") if pd.notna(row.get("payment_id")) else None,
            "payment_processor": row.get("payment_processor") if pd.notna(row.get("payment_processor")) else None,
            "payout_currency": row.get("payout_currency") if pd.notna(row.get("payout_currency")) else None,
            "paypal_transaction_id": row.get("paypal_transaction_id") if pd.notna(row.get("paypal_transaction_id")) else None,
            "permalink_url": row.get("permalink_url") if pd.notna(row.get("permalink_url")) else None,
            "sender_currency": row.get("sender_currency") if pd.notna(row.get("sender_currency")) else None,
            "source_name": row.get("source_name") if pd.notna(row.get("source_name")) else None,
        }
        records.append(record)

    return {"data": records}



def main(s3_bucket_ingest, s3_bucket_output, s3_key, access_key=None, secret_key=None):
    print("--- starting the process ---")
    ##csv_df = read_file()

    columns_spect = {
        "Charge date":"string",
        "Donation amount (sender currency)":"Float64",
        "Donation estimate (recipient currency)":"Float64",
        "Email address":"string",
        ###"id":"string",
        "First name":"string",
        "Permalink":"string",
        "Last name":"string",
        ###"facebook_fee",
        "Matching donation":"string",
        "Sender currency":"string",
        ###"net_payout_amount",
        "Payment processor":"string",
        "Challenge ID":"string",
        "Recipient currency":"string",
        "Charge action type":"string",
        "Campaign ID":"string",
        ##"gift_aid"
        "Charity ID":"string",
        "Charge time":"Int64",
        "Campaign owner name":"string",
        "Fundraiser title":"string",
        "Fundraiser type":"string",
        "Payment ID":"string",
        "Source name":"string",
        ##"donor_care_of"
        ##"donor_address_line_1"
        ##donor_address_line_2
        ##"donor_city"
        ##"donor_state"
        ##"donor_postal_code"
        ##"donor_country"
        "Donor PSID":"string",
        "PayPal Transaction ID":"string",
        "Campaign Owner PSID":"string"
    }

    aws_manager = None

    if access_key is None or secret_key is None:
        aws_manager = AWSClientManager()
    else:
        aws_manager = AWSClientManager(access_key, secret_key)

    object_from_s3 = aws_manager.read_csv_from_s3(s3_bucket_ingest,
                                                  s3_key)

    force_strings = {c: "string" for c, dt in columns_spect.items()
                     if str(dt).lower() in {"string", "str", "object"}}

    transactional_report_df = pd.read_csv(BytesIO(object_from_s3),
                                          dtype=force_strings,
                                          keep_default_na=False,
                                          na_filter=True,
                                          na_values=[""])



    transactional_report_df = rename_columns(transactional_report_df)
    transactional_report_df = validate_charge_action_type(transactional_report_df)
    transactional_report_df = make_transformations(transactional_report_df)
    transactional_report_json = build_json_from_df(transactional_report_df)
    json_string = json.dumps(transactional_report_json, indent=2)

    aws_manager.write_json_to_s3(s3_bucket_output,
                                 s3_key,
                                 json_string)

    s3_key_processed = s3_key.replace(".csv", "_processed.csv")
    aws_manager.rename_s3_object(s3_bucket_ingest, s3_key, s3_key_processed)
    print("--- write completed ---")

if __name__ == "__main__":
    bucket_ingest = os.environ.get("S3_BUCKET_INGEST")
    bucket_output = os.environ.get("S3_BUCKET_OUTPUT")
    key = os.environ.get("S3_KEY")
    aws_access_key = os.environ.get("AWS_ACCESS_KEY")
    aws_secret_key = os.environ.get("AWS_SECRET_KEY")



    sys.exit(main(bucket_ingest,bucket_output,key))