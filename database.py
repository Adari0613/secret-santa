import os
import psycopg
from psycopg.rows import dict_row


def get_connection():
    return psycopg.connect(
        os.environ['DATABASE_URL'],
        row_factory=dict_row
    )

def create_tables():
    conn=get_connection()
    cursor=conn.cursor()

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS groups (
        id BIGSERIAL PRIMARY KEY,
        name TEXT NOT NULL, 
        invite_code TEXT UNIQUE NOT NULL,
        host_token TEXT UNIQUE NOT NULL
        )
        ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS members (
    id BIGSERIAL PRIMARY KEY,
    group_id BIGINT NOT NULL REFERENCES groups(id),
    name TEXT NOT NULL,
    member_token TEXT UNIQUE NOT NULL,
    joined_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    
    UNIQUE(group_id,name)
    )
    ''')
    #UNIQUE(group_id, name) prevents someone from joining the same group twice using exactly the same name.

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS assignments (
        id BIGSERIAL PRIMARY KEY,
        group_id BIGINT NOT NULL REFERENCES groups(id),
        giver_id BIGINT NOT NULL REFERENCES members(id),
        receiver_id BIGINT NOT NULL REFERENCES members(id),
        
        UNIQUE(group_id,giver_id),
        UNIQUE(group_id,receiver_id),
        
        CHECK(giver_id != receiver_id)
    )''')


    cursor.execute('''
    CREATE TABLE IF NOT EXISTS wishlists (
        member_id BIGINT PRIMARY KEY REFERENCES members(id),
        group_id BIGINT NOT NULL REFERENCES groups(id),
        content TEXT NOT NULL DEFAULT '')
       '''
        )

    conn.commit()
    conn.close()

