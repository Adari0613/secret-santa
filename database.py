import sqlite3

def get_connection():
    conn=sqlite3.connect('secret_santa.db')
    conn.row_factory=sqlite3.Row
    return conn

def create_tables():
    conn=get_connection()
    cursor=conn.cursor()

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS groups (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL, 
        invite_code TEXT UNIQUE NOT NULL,
        host_token TEXT UNIQUE NOT NULL
        )
        ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    group_id INTERGER NOT NULL,
    name TEXT NOT NULL,
    member_token TEXT UNIQUE NOT NULL,
    joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY(group_id)
    REFERENCES groups(id),
    
    UNIQUE(group_id,name)
    )
    ''')
    #UNIQUE(group_id, name) prevents someone from joining the same group twice using exactly the same name.

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS assignments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        group_id INTEGER NOT NULL,
        giver_id INTEGER NOT NULL,
        receiver_id INTEGER NOT NULL,
        
        FOREIGN KEY (group_id) REFERENCES groups(id),
        FOREIGN KEY (giver_id) REFERENCES members(id),
        FOREIGN KEY (receiver_id) REFERENCES members(id),
        
        UNIQUE(group_id,giver_id),
        UNIQUE(group_id,receiver_id),
        
        CHECK(giver_id != receiver_id)
    )''')


    cursor.execute('''
    CREATE TABLE IF NOT EXISTS wishlists (
        member_id INTEGER PRIMARY KEY,
        group_id INTEGER NOT NULL,
        content TEXT NOT NULL DEFAULT '',
        
        FOREIGN KEY (member_id) REFERENCES members(id),
        FOREIGN KEY (group_id) REFERENCES groups(id))''',
        )

    conn.commit()
    conn.close()

