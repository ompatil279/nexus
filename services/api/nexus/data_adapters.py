"""No client-supplied queries, database names or endpoints."""

import asyncio
import ssl
from typing import Any

import aiomysql
import asyncpg
import boto3
from botocore.config import Config
from pymongo import AsyncMongoClient


def buckets(config: dict[str, Any]) -> int:
    client = boto3.client(
        "s3",
        aws_access_key_id=config["access"],
        aws_secret_access_key=config["secret"],
        aws_session_token=config.get("session"),
        region_name="us-east-1",
        config=Config(
            retries={"total_max_attempts": 1},
            connect_timeout=3,
            read_timeout=5,
            ignore_configured_endpoint_urls=True,
        ),
    )
    try:
        return len(client.list_buckets(MaxBuckets=50).get("Buckets", []))
    finally:
        client.close()


async def count(provider: str, config: dict[str, Any]) -> int:
    if provider == "aws":
        if not config["access"] or not config["secret"]:
            raise ValueError
        return await asyncio.to_thread(buckets, config)
    if provider == "postgres":
        conn = await asyncpg.connect(config["dsn"], timeout=4, command_timeout=4)
        try:
            return int(
                await conn.fetchval(
                    "SELECT count(*) FROM information_schema.tables WHERE table_schema NOT IN ('information_schema','pg_catalog')"
                )
            )
        finally:
            await conn.close()
    if provider == "mysql":
        db = await aiomysql.connect(
            host=config["host"],
            user=config["user"],
            password=config["password"],
            db=config["database"],
            ssl=ssl.create_default_context(),
            connect_timeout=4,
        )
        try:
            async with db.cursor() as cursor:
                await cursor.execute(
                    "SELECT count(*) FROM information_schema.tables WHERE table_schema=DATABASE()"
                )
                return int((await cursor.fetchone())[0])
        finally:
            db.close()
    if provider == "mongo":
        mongo: AsyncMongoClient[dict[str, Any]] = AsyncMongoClient(
            config["dsn"], tls=True, serverSelectionTimeoutMS=4000, retryReads=False
        )
        try:
            return len(
                await mongo.get_default_database().list_collection_names(
                    authorizedCollections=True
                )
            )
        finally:
            await mongo.close()
    raise ValueError
