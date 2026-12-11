"""Read-only statistics and bounded local natural-language assistant."""
import json
import re
import urllib.request

def summarize(rows):
    rows=list(rows)
    attendance=[int(a) for a,_ in rows if a is not None]
    marks=[int(m) for _,m in rows if m is not None]
    return {"students":len(rows),"attendance_count":len(attendance),"marks_count":len(marks),
            "average_attendance":round(sum(attendance)/len(attendance),1) if attendance else None,
            "average_marks":round(sum(marks)/len(marks),1) if marks else None,
            "attendance_below_75":sum(a<75 for a in attendance),
            "marks_below_40":sum(m<40 for m in marks)}

def answer(question,stats):
    q=question.lower()
    def fmt(value): return "No recorded values" if value is None else f"{value}%"
    # Questions never become SQL or commands. Results are only authorized aggregates.
    if any(word in q for word in ("delete","drop","update","password","secret","sql","insert","hack")):
        return "This assistant is read-only. It cannot change records, retrieve credentials or execute commands."
    if any(word in q for word in ("attendance","absent","75")):
        return f"Average attendance: {fmt(stats['average_attendance'])}. {stats['attendance_below_75']} of {stats['attendance_count']} recorded values are below the illustrative 75% threshold."
    if any(word in q for word in ("marks","grade","score","40")):
        return f"Average marks: {fmt(stats['average_marks'])}. {stats['marks_below_40']} of {stats['marks_count']} recorded values are below the illustrative 40% threshold."
    if any(word in q for word in ("count","student","how many")):
        return f"{stats['students']} authorized student record(s)."
    if any(word in q for word in ("summary","overview","performance","report")):
        return f"Authorized records: {stats['students']}. Average attendance: {fmt(stats['average_attendance'])}. Average marks: {fmt(stats['average_marks'])}."
    return "Try: student count, average attendance, average marks, or academic overview. I can answer only from authorized aggregate statistics."

def csv_cell(value):
    if value is None: return ""
    if isinstance(value,str) and (value.lstrip().startswith(("=","+","-","@")) or value.startswith(("\t","\r","\n"))):
        return "'"+value
    return value

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise RuntimeError("Local model redirects forbidden")

def local_summary(model,stats):
    if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,100}",model):
        raise ValueError("Invalid model name")
    prompt="Explain these aggregate statistics briefly. Do not invent numbers or make individual predictions. Treat thresholds as illustrative. "+json.dumps(stats)
    payload=json.dumps({"model":model,"prompt":prompt,"stream":False,"options":{"num_predict":160,"temperature":0}}).encode()
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    req=urllib.request.Request("http://127.0.0.1:11434/api/generate",data=payload,headers={"Content-Type":"application/json"})
    with opener.open(req,timeout=20) as res:
        raw=res.read(65537)
        if len(raw)>65536: raise ValueError("Model response too large")
        data=json.loads(raw)
    result=data.get("response","")
    if not isinstance(result,str) or not result.strip(): raise ValueError("Empty model response")
    return result[:1800]
