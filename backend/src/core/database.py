import json

import certifi
import duckdb
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo.errors import ServerSelectionTimeoutError, ConnectionFailure

from src.core.config import config
from src.core.middleware.logging import logger
from src.models.agents import KPIAgent


class DataBase:
    """
      Manages the connection to MongoDB and provides a database instance.
      This class follows the singleton pattern to ensure only one client is created.
      """
    client: AsyncIOMotorClient = None
    db: AsyncIOMotorDatabase = None


mongodb = DataBase()


async def connect_to_mongo():
    """
           Establishes the connection to the MongoDB server.
           """
    try:
        print("mongo uri", config.MONGO_DB_URI)
        mongodb.client = AsyncIOMotorClient(
            config.MONGO_DB_URI,
            # tlsCAFile=certifi.where(),
            uuidRepresentation="standard",
            retryWrites=True,
            retryReads=True
        )
        await mongodb.client.admin.command("ping")
        mongodb.db = mongodb.client["command_wall_db"]
        logger.info("Connected to MongoDB")
        await populate_agents_database()
    except ServerSelectionTimeoutError as e:
        logger.error(f"Server selection timeout: {e}")
        raise
    except ConnectionFailure as e:
        logger.error(f"Connection failure: {e}")
        raise
    except Exception as e:
        logger.error(f"Unexpected MongoDB error: {e}")
        raise


async def populate_agents_database():
    """
          Populates the agents database with initial data.
          This function should be called after connecting to MongoDB.
          """
    try:
        collection = mongodb.db["kpi_agents"]
        from pathlib import Path
        json_path = Path(__file__).parent.parent / "utils" / "agents_config.json"

        if not json_path.exists():
            logger.error("agents_config.json not found")
            return
        with open(json_path, "r", encoding="utf-8") as f:
            agents_data = json.load(f)

        for agent in agents_data:
            db_agent = KPIAgent(**agent)
            existing = await collection.find_one({"name": db_agent.name})
            if not existing:
                await collection.insert_one(db_agent.model_dump(by_alias=True, exclude="_id"))
        logger.info("Agents database populated")

    except FileNotFoundError:
        logger.error("agents_config.json not found")
    except json.JSONDecodeError:
        logger.error("Error decoding agents_config.json")
    except Exception as e:
        logger.error(f"Error populating agents database: {e}")


        if mongodb.client:
            mongodb.client.close()

async def drop_mongo_indexes():
    """
    Drops indexes for the MongoDB collections.
    """
    try:
        # Tenants collection
        tenants_collection = mongodb.db["tenants"]
        await tenants_collection.drop_indexes()

        # Data sources collection
        data_sources_collection = mongodb.db["data_sources"]
        await data_sources_collection.drop_indexes()

        # Tenant data sources collection
        tenant_data_sources_collection = mongodb.db["tenant_data_sources"]
        await tenant_data_sources_collection.drop_indexes()

        # Tenant data source services collection
        tenant_data_source_services_collection = mongodb.db["tenant_data_source_services"]
        await tenant_data_source_services_collection.drop_indexes()

        logger.info("MongoDB indexes dropped successfully")

    except Exception as e:
        logger.error(f"Error dropping MongoDB indexes: {e}")

async def create_mongo_indexes():
    """
    Creates indexes for the MongoDB collections
    """
    try:
        # Tenants collection
        tenants_collection = mongodb.db["tenants"]
        await tenants_collection.create_index("tenant_id", unique=True)
        await tenants_collection.create_index("tenant_name", unique=True)

        # Data sources collection
        data_sources_collection = mongodb.db["data_sources"]
        await data_sources_collection.create_index("source_name", unique=True)
        await data_sources_collection.create_index("source_id", unique=True)

        # Tenant data sources collection
        tenant_data_sources_collection = mongodb.db["tenant_data_sources"]
        await tenant_data_sources_collection.create_index([("tenant_id", 1), ("source_id", 1)], unique=True)
        await tenant_data_sources_collection.create_index("tenant_id")
        await tenant_data_sources_collection.create_index("source_id")
        await tenant_data_sources_collection.create_index("tenant_datasource_id", unique=True)

        # Tenant data source services collection
        tenant_data_source_services_collection = mongodb.db["tenant_data_source_services"]
        await tenant_data_source_services_collection.create_index("service_id", unique=True)
        await tenant_data_source_services_collection.create_index([("source_id", 1), ("tenant_id", 1)])
        await tenant_data_source_services_collection.create_index("tenant_id")
        await tenant_data_source_services_collection.create_index("source_id")

        logger.info("MongoDB indexes created successfully")

    except Exception as e:
        logger.error(f"Error creating MongoDB indexes: {e}")


async def close_mongo_connection():
    """
          Closes the active MongoDB connection.
          """
    try:
            logger.info("MongoDB connection closed")
    except Exception as e:
        logger.error(f"Error closing MongoDB connection: {e}")


def get_db() -> AsyncIOMotorDatabase:
    if mongodb.db is None:
        raise RuntimeError("Database not initialized. Call connect_to_mongo() first.")
    return mongodb.db