# This file holds utility functions required for establishing connection and getting metadata of db.
from sqlalchemy import create_engine, inspect


# function to establish connection with database
def connect_with_db(password : str, db_name : str,username = 'root', host = 'localhost', port = 3306):

    # dialect + driver: // username: password @ host:port / database
    engine = create_engine(f'mysql+mysqlconnector://{username}:{password}@{host}:{port}/{db_name}')

    conn = engine.connect()

    print('Connection Established successfully with database.')

    return engine, conn


# ------------ functions to get meta data about tables in db

# to get the type of relationship between tables
def infer_relationship_type(inspector, table, fk):
    col_name = fk['constrained_columns'][0]

    # Get all unique constraints and PKs
    pk = inspector.get_pk_constraint(table).get('constrained_columns', [])
    uniques = [uc['column_names'] for uc in inspector.get_unique_constraints(table)]

    # Flatten unique constraints
    flat_uniques = set()
    for uc in uniques:
        flat_uniques.update(uc)

    # Case 1: Primary Key = Foreign Key => One-to-One
    if col_name in pk:
        return "One-to-One"

    # Case 2: Foreign Key is Unique => One-to-One
    if col_name in flat_uniques:
        return "One-to-One"

    # Case 3: Default => Many-to-One
    return "Many-to-One"


# to generate all meta data about table
def get_metadata(engine):
    meta_data = {'tables': {}}

    # get table names
    inspector = inspect(engine)
    table_names = inspector.get_table_names()

    # store all metadata(columns, column type, fk, pk, relationships) in dictionary
    for table in table_names:
        columns = inspector.get_columns(table)

        # get foreign keys and primary keys
        foreign_keys = inspector.get_foreign_keys(table)
        primary_keys = inspector.get_pk_constraint(table).get('constrained_columns', [])

        meta_data['tables'][table] = {
            'columns': {},
            'pk': primary_keys,
            'foreign_keys': []
        }

        for column in columns:
            column_name = column['name']
            column_type = column['type']
            meta_data['tables'][table]['columns'][column_name] = column_type

        for fk in foreign_keys:
            relation_type = infer_relationship_type(inspector, table, fk)
            meta_data['tables'][table]['foreign_keys'].append({
                'column': fk['constrained_columns'][0],
                'ref_table': fk['referred_table'],
                'ref_column': fk['referred_columns'][0],
                'relationship_type': relation_type
            })
    return meta_data

