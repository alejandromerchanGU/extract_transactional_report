import boto3
import logging
from botocore.exceptions import BotoCoreError, NoCredentialsError, ClientError
import json



class AWSClientManager:

    def __init__(self, aws_access_key_id=None, aws_secret_access_key=None, region_name="us-east-1"):
        self.aws_access_key_id = aws_access_key_id
        self.aws_secret_access_key = aws_secret_access_key
        self.region_name = region_name

    def get_s3_client(self):
        try:
            if self.aws_access_key_id and self.aws_secret_access_key:
                logging.info("Creando cliente S3 con credenciales explícitas")
                return boto3.client(
                    "s3",
                    aws_access_key_id=self.aws_access_key_id,
                    aws_secret_access_key=self.aws_secret_access_key,
                    region_name=self.region_name,
                )
            else:
                logging.info("Creando cliente S3 con credenciales implícitas (IAM Role / entorno / profile)")
                return boto3.client("s3", region_name=self.region_name)

        except (BotoCoreError, NoCredentialsError, ClientError) as e:
            logging.error(f"Error creando cliente S3: {e}")
            raise

    def read_csv_from_s3(self, bucket: str, key: str):

        s3 = self.get_s3_client()
        try:
            logging.info(f"Leyendo s3://{bucket}/{key}")
            obj = s3.get_object(Bucket=bucket, Key=key)
            body = obj["Body"].read()
            return body
        except Exception as e:
            logging.error(f"Error leyendo CSV desde s3://{bucket}/{key}: {e}")
            raise

    def write_json_to_s3(self, bucket: str, key: str, data, indent: int = 2):
        s3 = self.get_s3_client()
        try:
            if key.endswith(".csv"):
                json_key = key[:-4] + ".json"
            else:
                json_key = key + ".json"


            if isinstance(data, (dict, list)):
                json_body = json.dumps(data, indent=indent)
            elif isinstance(data, str):
                json_body = data
            else:
                raise ValueError("El parámetro 'data' debe ser dict, list o str JSON")

            logging.info(f"Escribiendo JSON en s3://{bucket}/{json_key}")
            s3.put_object(Bucket=bucket, Key=json_key, Body=json_body.encode("utf-8"))

            return f"s3://{bucket}/{json_key}"

        except Exception as e:
            logging.error(f"Error escribiendo JSON en s3://{bucket}/{key}: {e}")
            raise

    def rename_s3_object(self, bucket: str, old_key: str, new_key: str):
        """
        Renombra un objeto en S3 copiándolo a una nueva clave y eliminando la original.
        """
        s3 = self.get_s3_client()
        try:
            logging.info(f"Renombrando s3://{bucket}/{old_key} -> s3://{bucket}/{new_key}")

            # Copiar a la nueva key
            copy_source = {"Bucket": bucket, "Key": old_key}
            s3.copy_object(Bucket=bucket, CopySource=copy_source, Key=new_key)

            # Borrar el archivo original
            s3.delete_object(Bucket=bucket, Key=old_key)

            logging.info(f"Archivo renombrado exitosamente a s3://{bucket}/{new_key}")
            return f"s3://{bucket}/{new_key}"

        except Exception as e:
            logging.error(f"Error renombrando objeto en s3://{bucket}/{old_key}: {e}")
            raise