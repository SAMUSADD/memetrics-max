
import os, json, time, sqlite3, secrets
from typing import List, Optional
from fastapi import FastAPI, UploadFile, File, Form, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE = os.path.dirname(__file__)
DB = os.path.join(BASE, "memetrics.db")
UP = os.path.join(BASE, "uploads")
os.makedirs(UP, exist_ok=True)

ADMIN_SECRET = os.environ.get("MEMETRICS_ADMIN_SECRET", "letmein")

app = FastAPI(title="MeMetrics API v4 MAX FULL")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

def db():
    con = sqlite3.connect(DB); con.row_factory = sqlite3.Row; return con

def init():
    con = db(); cur = con.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,name TEXT,email TEXT,region TEXT,avatar TEXT,doc_verified INT DEFAULT 0,video_verified INT DEFAULT 0,created_at INT)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS posts(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id TEXT,text TEXT,images TEXT,likes INT DEFAULT 0,comments INT DEFAULT 0,sponsors INT DEFAULT 0,shares INT DEFAULT 0,created_at INT)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS achievements(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id TEXT,title TEXT,description TEXT,evidence TEXT,verified INT DEFAULT 0,created_at INT)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS chats(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id TEXT,role TEXT,content TEXT,created_at INT)""")
    # Seeds
    if cur.execute("SELECT COUNT(*) c FROM users").fetchone()["c"] == 0:
        cur.execute("INSERT INTO users(id,name,email,region,created_at) VALUES(?,?,?,?,?)", ("demo1","Emily Chen","emily@example.com","Global",int(time.time())))
        cur.execute("INSERT INTO users(id,name,email,region,created_at) VALUES(?,?,?,?,?)", ("demo2","Fatima Noor","fatima@example.com","Europe",int(time.time())))
    if cur.execute("SELECT COUNT(*) c FROM posts").fetchone()["c"] == 0:
        cur.execute("INSERT INTO posts(user_id,text,images,created_at,likes,comments) VALUES(?,?,?,?,?,?)", ("demo1","Just completed AWS Cloud Practitioner! 🎉 Eligible for a micro‑loan via MeMetrics.","[]",int(time.time())-3600,18,4))
        cur.execute("INSERT INTO posts(user_id,text,images,created_at,likes,comments) VALUES(?,?,?,?,?,?)", ("demo2","Bootcamp done & interview at Revolut 🙏 🚀","[]",int(time.time())-1800,26,6))
    if cur.execute("SELECT COUNT(*) c FROM achievements").fetchone()["c"] == 0:
        cur.execute("INSERT INTO achievements(user_id,title,description,verified,created_at) VALUES(?,?,?,?,?)", ("demo1","AWS Certified Cloud Practitioner","Credential ID ABC-123",0,int(time.time())-5000))
        cur.execute("INSERT INTO achievements(user_id,title,description,verified,created_at) VALUES(?,?,?,?,?)", ("demo2","Full‑Stack Bootcamp Graduate","Completed 16-week program",1,int(time.time())-4500))
    con.commit(); con.close()
init()

# ---------- DVI ----------
class DviIn(BaseModel):
    skills: float = 50; projects: float = 50; certifications: float = 50; finance: float = 50; resilience: float = 50
def clamp(x): return max(0,min(100,x))
def calc(p:DviIn):
    w={"skills":0.28,"projects":0.22,"certifications":0.18,"finance":0.12,"resilience":0.20}
    total=sum(clamp(getattr(p,k))/100*w[k] for k in w); d=int(round(total*900))
    return max(0,min(900,d))

@app.post("/predict")
def predict(p:DviIn): 
    d=calc(p); return {"dvi":d}

# ---------- Auth & verification ----------
@app.post("/auth/register")
def reg(name:str=Form(...), email:str=Form(...), region:str=Form("Global")):
    uid = secrets.token_hex(8); con=db()
    con.execute("INSERT INTO users(id,name,email,region,created_at) VALUES(?,?,?,?,?)",(uid,name,email,region,int(time.time()))); con.commit(); con.close()
    return {"user_id":uid,"name":name,"email":email,"region":region}

@app.get("/auth/status")
def status(user_id:str):
    con=db(); r=con.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone(); con.close()
    if not r: return {"exists":False}
    return {"exists":True,"name":r["name"],"email":r["email"],"region":r["region"],"avatar": ("/uploads/"+r["avatar"]) if r["avatar"] else None,"doc_verified":bool(r["doc_verified"]),"video_verified":bool(r["video_verified"])}

@app.post("/auth/verify/document")
async def vdoc(user_id:str=Form(...), file:UploadFile=File(...)):
    data = await file.read(); ok = (len(data)/1024) > 50
    with open(os.path.join(UP, f"doc_{user_id}_{int(time.time())}_{file.filename}"), "wb") as f: f.write(data)
    con=db(); con.execute("UPDATE users SET doc_verified=? WHERE id=?", (1 if ok else 0, user_id)); con.commit(); con.close()
    return {"doc_ok":ok}

@app.post("/auth/verify/video")
async def vvid(user_id:str=Form(...), file:UploadFile=File(...)):
    data = await file.read(); ok = (len(data)/1024) > 200
    with open(os.path.join(UP, f"vid_{user_id}_{int(time.time())}_{file.filename}"), "wb") as f: f.write(data)
    con=db(); con.execute("UPDATE users SET video_verified=? WHERE id=?", (1 if ok else 0, user_id)); con.commit(); con.close()
    return {"liveness_ok":ok}

# ---------- Profile ----------
@app.post("/profile/avatar")
async def avatar(user_id:str=Form(...), file:UploadFile=File(...)):
    img = await file.read(); name=f"avatar_{user_id}_{int(time.time())}.jpg"
    with open(os.path.join(UP, name),"wb") as f: f.write(img)
    con=db(); con.execute("UPDATE users SET avatar=? WHERE id=?", (name,user_id)); con.commit(); con.close()
    return {"avatar":"/uploads/"+name}

@app.post("/profile/achievement/add")
async def ach_add(user_id:str=Form(...), title:str=Form(...), description:str=Form(""), evidence:UploadFile=File(None)):
    path=None
    if evidence:
        data=await evidence.read(); name=f"evidence_{user_id}_{int(time.time())}_{evidence.filename}"
        with open(os.path.join(UP,name),"wb") as f: f.write(data)
        path="/uploads/"+name
    con=db(); con.execute("INSERT INTO achievements(user_id,title,description,evidence,created_at) VALUES(?,?,?,?,?)",(user_id,title,description,path,int(time.time()))); con.commit(); con.close()
    return {"ok":True}

@app.get("/profile/achievement/list")
def ach_list(user_id:str):
    con=db(); rows=con.execute("SELECT * FROM achievements WHERE user_id=? ORDER BY created_at DESC",(user_id,)).fetchall(); con.close()
    return {"achievements":[{**dict(r)} for r in rows]}

# ---------- Admin ----------
@app.get("/admin/achievement/pending")
def admin_pending(secret:str):
    if secret != ADMIN_SECRET: raise HTTPException(403, "Forbidden")
    con=db(); rows=con.execute("SELECT a.*, u.name FROM achievements a LEFT JOIN users u ON a.user_id=u.id WHERE a.verified=0 ORDER BY a.created_at DESC").fetchall(); con.close()
    return {"pending":[{**dict(r)} for r in rows]}

@app.post("/admin/achievement/verify")
def admin_verify(secret:str=Form(...), ach_id:int=Form(...), approve:int=Form(1)):
    if secret != ADMIN_SECRET: raise HTTPException(403, "Forbidden")
    con=db(); con.execute("UPDATE achievements SET verified=? WHERE id=?", (1 if approve else 0, ach_id)); con.commit(); con.close()
    return {"ok":True}

# ---------- Feed ----------
@app.get("/feed/all")
def feed_all(offset:int=0, limit:int=10):
    con=db(); rows=con.execute("""SELECT p.*, u.name, u.avatar FROM posts p LEFT JOIN users u ON p.user_id=u.id
                                  ORDER BY p.created_at DESC LIMIT ? OFFSET ?""",(limit,offset)).fetchall(); con.close()
    out=[]
    for r in rows:
        out.append(dict(id=r["id"], user_id=r["user_id"], text=r["text"], images=json.loads(r["images"] or "[]"),
                        likes=r["likes"], comments=r["comments"], sponsors=r["sponsors"], shares=r["shares"],
                        created_at=r["created_at"], name=r["name"] or "User", avatar=("/uploads/"+r["avatar"]) if r["avatar"] else None))
    return {"posts": out}

@app.post("/feed/post")
async def feed_post(user_id:str=Form(...), text:str=Form(""), images:List[UploadFile]=File(None)):
    paths=[]
    if images:
        for f in images[:6]:
            data=await f.read(); fname=f"img_{user_id}_{int(time.time())}_{secrets.token_hex(3)}_{f.filename}"
            with open(os.path.join(UP,fname),"wb") as out: out.write(data)
            paths.append("/uploads/"+fname)
    con=db(); con.execute("INSERT INTO posts(user_id,text,images,created_at) VALUES(?,?,?,?)",(user_id,text,json.dumps(paths),int(time.time()))); con.commit(); con.close()
    return {"ok":True,"images":paths}

@app.post("/feed/like")
def like(post_id:int=Form(...), kind:str=Form("like")):
    field={"like":"likes","comment":"comments","sponsor":"sponsors","share":"shares"}.get(kind,"likes")
    con=db(); con.execute(f"UPDATE posts SET {field}={field}+1 WHERE id=?", (post_id,)); con.commit(); con.close()
    return {"ok":True}

# ---------- Opportunities ----------
@app.get("/mitra/opportunities")
def opps(region:str=Query("Global"), skills:int=Query(50), projects:int=Query(50), certifications:int=Query(50)):
    base=[
        {"title":"Scholarship: Tech Reskilling","region":"Global","min_skill":0,"type":"scholarship","level":"All","desc":"Covers tuition for 12-week online upskilling."},
        {"title":"Junior Data Analyst • Remote","region":"Global","min_skill":50,"type":"job","level":"Entry","desc":"Join a distributed team, SQL+Excel focus."},
        {"title":"Fintech Internship • Berlin","region":"Europe","min_skill":60,"type":"job","level":"Entry","desc":"Build internal tools, Python/JS."},
        {"title":"Micro-loan • Partner Bank (MENA)","region":"MENA","min_skill":55,"type":"finance","level":"All","desc":"Low APR for DVI ≥ 760."}
    ]
    reg=region.lower(); ok=lambda o: (o["region"].lower() in (reg,"global")) and (skills>=o["min_skill"])
    return {"opportunities":[o for o in base if ok(o)]}

# ---------- Mitra chat ----------
class ChatIn(BaseModel):
    user_id:str; message:str; dvi:Optional[int]=0; region:Optional[str]="Global"
def remember(uid,role,content):
    con=db(); con.execute("INSERT INTO chats(user_id,role,content,created_at) VALUES(?,?,?,?)",(uid,role,content,int(time.time()))); con.commit(); con.close()
@app.post("/mitra/chat")
def chat(inp:ChatIn):
    remember(inp.user_id,"user",inp.message); m=inp.message.lower()
    if "resume" in m: reply="3-line resume: Shipped project results, growing cloud skills, consistent practice. Seeking entry roles."
    elif "plan" in m or "+" in m: reply="+50 DVI in ~2–4 weeks: 1) micro-cert, 2) small feature, 3) 20m daily reps."
    elif "match" in m: reply=f"Region {inp.region}, DVI {inp.dvi}. Prioritizing beginner-friendly opps."
    else: reply="Want a weekly checklist and two matched opportunities?"
    remember(inp.user_id,"assistant",reply); return {"reply":reply}

app.mount("/uploads", StaticFiles(directory=UP), name="uploads")
