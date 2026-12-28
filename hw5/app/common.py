import os
from itertools import combinations
from typing import Any, Iterator

import boto3
from botocore.client import BaseClient
from botocore.config import Config

S3_ENDPOINT = os.environ.get("S3_ENDPOINT", "http://localhost:9000")
S3_KEY = os.environ.get("S3_KEY", "hhadmin")
S3_SECRET = os.environ.get("S3_SECRET", "hhsecret123")
BUCKET = "hh-lake"
RAW_KEY = "raw/hh_vacancies.jsonl"
DEVOPS_ROLE_ID = "160"
STACK_SIZES = (1, 2, 3)


def s3_client(endpoint: str = S3_ENDPOINT) -> BaseClient:
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=S3_KEY,
        aws_secret_access_key=S3_SECRET,
        region_name="us-east-1",
        config=Config(retries={"max_attempts": 3}),
    )


def is_devops(vacancy: dict[str, Any]) -> bool:
    if any(role.get("id") == DEVOPS_ROLE_ID for role in vacancy.get("professional_roles") or []):
        return True
    name = (vacancy.get("name") or "").lower()
    return "devops" in name or "девопс" in name


def clean_skills(vacancy: dict[str, Any]) -> list[str]:
    return sorted({skill.strip() for skill in vacancy.get("key_skills") or [] if skill and skill.strip()})


def skill_stacks(skills: list[str], size: int) -> Iterator[tuple[str, ...]]:
    return combinations(skills, size)
