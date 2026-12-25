from flask import Flask, render_template,request,redirect,url_for,jsonify

from urllib.parse import urlparse
import secrets
import psycopg
import random
from database import get_connection, create_tables

from dotenv import load_dotenv
load_dotenv()

app=Flask(__name__)

create_tables()

@app.route("/")

def home():
    return render_template("index.html")

#host creates grp
@app.route("/create",methods=["GET","POST"])
def create_group():

    if request.method == "POST":
        group_name=request.form["group_name"].strip()

        if not group_name:
            return "Group name cannot be empty!",400

        #generate two secret random tokens
        invite_code=secrets.token_urlsafe(8)
        host_token=secrets.token_urlsafe(16)

        conn=get_connection()
        cursor=conn.cursor()

        cursor.execute('''
        INSERT INTO groups (name,invite_code,host_token)
        VALUES (%s,%s,%s)
        ''',
        (group_name,invite_code,host_token))

        conn.commit()
        conn.close()

        return redirect(url_for("host_dashboard", host_token=host_token))
    return render_template("create.html")


#host dashboard
@app.route("/host/<host_token>")

def host_dashboard(host_token):

    conn=get_connection()
    cursor=conn.cursor()

    cursor.execute(
        "SELECT * FROM groups WHERE host_token = %s",
        (host_token,)
    )

    group = cursor.fetchone()
    

    if group is None:
        conn.close()
        return "Group not found!",404

    cursor.execute(
        "SELECT COUNT(*) AS count FROM members WHERE group_id=%s",
        (group['id'],)
    )

    member_count=cursor.fetchone()['count']
    cursor.execute(
            "SELECT COUNT(*) AS count FROM assignments WHERE group_id=%s",
            (group['id'],)
        )
    draw_completed=cursor.fetchone()['count']>0
    conn.close()

    invite_link=url_for("join_group",invite_code=group["invite_code"],_external=True)

    members_api=url_for(
        "group_members",
        host_token=host_token
    )

    return render_template(
        "host.html",
        group=group,
        invite_link=invite_link,
        members_api=members_api,
        member_count=member_count,
        draw_completed=draw_completed,
        host_token=host_token
    )



#join grp

@app.route("/join/<invite_code>", methods=['GET','POST'])
def join_group(invite_code):

    conn=get_connection()
    cursor=conn.cursor()

    cursor.execute(
        "SELECT * FROM groups WHERE invite_code=%s",
        (invite_code,)
    )

    group=cursor.fetchone()

    if group is None:
        return "Invalid invite link!",404

    if request.method=='POST':
        member_name=request.form['member_name'].strip()
        wishlist=request.form.get("wishlist","").strip()

        if not member_name:
            conn.close()
            return "Please enter your name!", 400

        if len(wishlist)>1500:
            conn.close()
            return "Wishlist is too long!",400

        member_token=secrets.token_urlsafe(24)

        try:
            #add particpant
            cursor.execute('''
            INSERT INTO members (group_id,name,member_token)
            VALUES (%s,%s,%s)
            RETURNING id'''
                           , (group['id'],member_name,member_token))

            member_id=cursor.fetchone()['id']

            #save wishlist
            cursor.execute('''
                INSERT INTO wishlists (member_id,group_id,content) VALUES (%s,%s,%s)''',(member_id,group['id'],wishlist))
            conn.commit()
            conn.close()

            return redirect(
                url_for(
                    'participant_waiting',
                    member_token=member_token
                )
            )
        except psycopg.IntegrityError:
            conn.rollback()
            conn.close()

            return render_template(
                'join.html',
                group=group,
                error='This name has already joined the group!'
            )
        return redirect(
            url_for("participant_waiting",
                    member_token=member_token)
        )
    conn.close()
    return render_template('join.html',group=group)






#participant waiting page


@app.route("/participant/<member_token>")

def participant_waiting(member_token):

    conn=get_connection()
    cursor=conn.cursor()

    cursor.execute('''
    SELECT members.name,groups.name AS group_name
    FROM members
    JOIN groups ON members.group_id=groups.id
    WHERE members.member_token=%s'''
                   , (member_token,))

    member=cursor.fetchone()
    conn.close()

    if member is None:
        return "Participant not found!",404

    return render_template (
        'waiting.html',
        member_name=member['name'],
        group_name=member['group_name'],
        member_token=member_token
    )





#HOST GETS PARTICIPANT LIST
@app.route('/api/host/<host_token>/members')
def group_members(host_token):
    conn=get_connection()
    cursor=conn.cursor()

    cursor.execute("SELECT id FROM groups WHERE host_token=%s",
                   (host_token,))

    group=cursor.fetchone()

    if group is None:
        conn.close()
        return jsonify({'error':'unauthorized'}),403

    cursor.execute('''
    SELECT name FROM members
    WHERE group_id=%s
    ORDER BY joined_at,id''',
    (group['id'],))

    members=cursor.fetchall()
    conn.close()

    return jsonify({
        "members":[member['name'] for member in members],
        "count":len(members)
    })





@app.route("/enter-invite",methods=['POST'])
def enter_invite():

    invite_link=request.form["invite_link"].strip()
    parsed_url=urlparse(invite_link)
    path=parsed_url.path.strip("/")
    parts=path.split("/")

    #exoected formate = /join/invitecode
    if len(parts)==2 and parts[0]=='join':
        invite_code=parts[1]

        return redirect(
            url_for("join_group", invite_code=invite_code)
        )
    return "Invalid invite link!",400



@app.route("/host/<host_token>/draw",methods=["POST"])
def start_draw(host_token):
    conn=get_connection()
    cursor=conn.cursor()

    #find the grp belonging to the host
    cursor.execute(
        "SELECT id FROM groups WHERE host_token=%s", (host_token,)
    )

    group=cursor.fetchone()

    if group is None:
        conn.close()
        return 'Unauthorized!',403
    group_id=group['id']


    #check whether draw alr exists
    cursor.execute(
        'SELECT COUNT(*) AS count FROM assignments WHERE group_id=%s', (group_id,)
    )
    result=cursor.fetchone()['count']

    
    if result>0:
        
        conn.close()
        return "The draw has already happened!",400

    #get all participants
    cursor.execute(
        'SELECT id FROM members WHERE group_id=%s',
        (group_id,)
    )
    members=cursor.fetchall()
    member_ids=[member['id'] for member in members]

    if len(member_ids)<2:
        
        conn.close()
        return "At least 2 participants are required!",400

    #create random derangement
    receivers=member_ids.copy()

    while True:
        random.shuffle(receivers)

        if all(
            giver != receiver for giver, receiver in zip(member_ids,receivers)):
            break
        

    #store assignments
    assignments=[
        (group_id,giver,receiver)
        for giver, receiver in zip(member_ids, receivers)
    ]

    cursor.executemany('''
    INSERT INTO assignments
    (group_id, giver_id,receiver_id) VALUES (%s,%s,%s)''', assignments)

    conn.commit()
    conn.close()

    return redirect(
        url_for("host_dashboard", host_token=host_token)
    )


@app.route("/api/participant/<member_token>")

def participant_result(member_token):
    conn=get_connection()
    cursor=conn.cursor()

    cursor.execute('''
    SELECT receiver.name AS recipient,
     COALESCE(w.content,'') AS wishlist
     FROM members AS giver
    
    JOIN assignments AS a ON giver.id=a.giver_id
    
    JOIN members AS receiver ON a.receiver_id=receiver.id

    LEFT JOIN wishlists AS w
        ON receiver.id=w.member_id

    
    WHERE giver.member_token=%s''',
    (member_token,))

    result=cursor.fetchone()
    conn.close()

    if result is None:
        return jsonify({'drawn':False})
    return jsonify({
        'drawn':True,
        'recipient':result['recipient'],
        'wishlist':result['wishlist']
    })






    
if __name__ == "__main__":
    app.run(debug=True)