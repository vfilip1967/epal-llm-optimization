"""Create/reset staff accounts from the command line.   manage_users.py add NAME admin|editor | reset NAME | list"""
import sys; sys.path.insert(0, "/srv/llm/rag")
import admin
cmd = sys.argv[1] if len(sys.argv) > 1 else ""
with admin.dbc() as db:
    if cmd == "add" and len(sys.argv) == 4 and sys.argv[3] in ("admin", "editor"):
        n, role = sys.argv[2].lower(), sys.argv[3]; tp = admin.temp_password()
        if db.execute("select 1 from users where username=%s", (n,)).fetchone(): sys.exit("user exists")
        db.execute("insert into users(username,pw_hash,role) values(%s,%s,%s)", (n, admin.hash_pw(tp), role))
        db.execute("insert into admin_audit(username,action,detail) values('cli','user_added',%s)", (f"{n}:{role}",))
        print(f"Created {role} '{n}'.  Temporary password (shown once, must be changed at first login): {tp}")
    elif cmd == "reset" and len(sys.argv) == 3:
        tp = admin.temp_password()
        if not db.execute("update users set pw_hash=%s, must_change=true, pwver=pwver+1, active=true where username=%s", (admin.hash_pw(tp), sys.argv[2].lower())).rowcount: sys.exit("no such user")
        print(f"New temporary password for '{sys.argv[2]}': {tp}")
    elif cmd == "list":
        for r in db.execute("select username, role, active, must_change, last_login::timestamp(0) from users order by 1"): print(*r)
    else: sys.exit(__doc__)
