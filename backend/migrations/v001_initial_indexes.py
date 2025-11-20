def upgrade(db):
    """
    Creates initial indexes for the main collections based on the Pydantic models.
    """
    print("Applying migration v001: Creating initial indexes...")

    # KPI Packs
    db.kpipacks.create_index([("name", 1)], unique=True)
    db.kpipacks.create_index([("sector", 1)])
    db.kpipacks.create_index([("category", 1)])

    # Super KPIs
    db.superkpis.create_index([("name", 1)], unique=True)
    db.superkpis.create_index([("tags", 1)])

    # Agents
    db.agents.create_index([("name", 1)], unique=True)

    # Client-linked KPIs
    db.clientlinkedkpis.create_index([("client_id", 1)], unique=True)

    # KPI Visualization
    db.kpiwidgets.create_index([("widget_name", 1)])
    db.kpicards.create_index([("card_name", 1)])
    db.kpitemplates.create_index([("name", 1)])
    db.kpitemplates.create_index([("client_id", 1)])

    print("Migration v001 completed.")


def downgrade(db):
    """
    Drops the initial indexes.
    """
    print("Rolling back migration v001: Dropping initial indexes...")

    # KPI Packs
    db.kpipacks.drop_index("name_1")
    db.kpipacks.drop_index("sector_1")
    db.kpipacks.drop_index("category_1")

    # Super KPIs
    db.superkpis.drop_index("name_1")
    db.superkpis.drop_index("tags_1")

    # Agents
    db.agents.drop_index("name_1")

    # Client-linked KPIs
    db.clientlinkedkpis.drop_index("client_id_1")

    # KPI Visualization
    db.kpiwidgets.drop_index("widget_name_1")
    db.kpicards.drop_index("card_name_1")
    db.kpitemplates.drop_index("name_1")
    db.kpitemplates.drop_index("client_id_1")

    print("Rollback v001 completed.")