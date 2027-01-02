"""Render a review video using source footage + actual Beach Assistant API results.
No interpolated detections or invented poses. Risk is a heuristic, not a diagnosis.
Usage: python scripts/render_operator_demo.py input.mp4 results.json output.mp4
"""
import argparse
import bisect
import json
from pathlib import Path
import cv2
import numpy as np

def main():
    p = argparse.ArgumentParser()
    p.add_argument("video")
    p.add_argument("results")
    p.add_argument("output")
    p.add_argument("--credit", default="Authorised source footage")
    args = p.parse_args()
    data = json.loads(Path(args.results).read_text())
    frames = sorted(data["results"] if isinstance(data,dict) else data,key=lambda f:f["timestamp_ms"])
    if not frames:
        raise ValueError("No analysed frames")
    times = [f["timestamp_ms"] for f in frames]
    cap = cv2.VideoCapture(args.video)
    if not cap.isOpened():
        raise ValueError("Unable to read source video")
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    out = cv2.VideoWriter(args.output,cv2.VideoWriter_fourcc(*"mp4v"),fps,(1280,720))
    if not out.isOpened():
        raise ValueError("Unable to open output")
    font = cv2.FONT_HERSHEY_SIMPLEX
    ink=(230,239,245); soft=(145,167,180); cyan=(240,210,65); amber=(45,170,250)
    def txt(img,s,x,y,size=.55,color=ink,th=1):
        cv2.putText(img,str(s),(int(x),int(y)),font,size,color,th,cv2.LINE_AA)
    colors={"LOW":(150,218,65),"MEDIUM":amber,"HIGH":(70,95,245),"CRITICAL":(55,55,250)}
    count=0; observed=0
    try:
        while True:
            ok,src=cap.read()
            if not ok: break
            ms=1000*count/fps
            pos=bisect.bisect_left(times,ms)
            candidates=[i for i in (pos-1,pos) if 0<=i<len(frames)]
            i=min(candidates,key=lambda j:abs(times[j]-ms))
            frame=frames[i] if abs(times[i]-ms)<=350 else None
            img=np.full((720,1280,3),(22,17,13),np.uint8)
            txt(img,"BEACH / ASSISTANT",25,40,1.05,ink,2)
            txt(img,"OBSERVATION LAB  |  ACTUAL MODEL OUTPUT",25,64,.48,cyan)
            cv2.line(img,(24,80),(1255,80),(75,63,49),1)
            h,w=src.shape[:2]
            scale=min(850/w,548/h)
            dw,dh=round(w*scale),round(h*scale)
            ox=24+(850-dw)//2; oy=96+(548-dh)//2
            img[oy:oy+dh,ox:ox+dw]=cv2.resize(src,(dw,dh))
            tracks=frame.get("swimmers",[]) if frame else []
            observed+=len(tracks)
            if frame:
                sx=dw/frame["video_width"]; sy=dh/frame["video_height"]
                def point(b): return (int(ox+(b["x"]+b["w"]/2)*sx),int(oy+(b["y"]+b["h"]/2)*sy))
                for t in tracks:
                    color=colors.get(t.get("risk_level"),cyan)
                    b=t["bbox"]
                    x,y=int(ox+b["x"]*sx),int(oy+b["y"]*sy)
                    xx,yy=int(x+b["w"]*sx),int(y+b["h"]*sy)
                    prev=None; prev_ms=None
                    for j in range(bisect.bisect_left(times,ms-3500),i+1):
                        match=next((a for a in frames[j].get("swimmers",[]) if a["track_id"]==t["track_id"]),None)
                        if match is None: prev=None; continue
                        pt=point(match["bbox"])
                        if prev is not None and times[j]-prev_ms<=750: cv2.line(img,prev,pt,color,2,cv2.LINE_AA)
                        prev,prev_ms=pt,times[j]
                    cv2.rectangle(img,(x,y),(xx,yy),color,2)
                    label=f'#{t["track_id"]}  {t["confidence"]*100:.0f}%'
                    tw=cv2.getTextSize(label,font,.46,1)[0][0]
                    ly=max(oy+17,y)
                    cv2.rectangle(img,(x,ly-17),(x+tw+8,ly+2),(23,20,15),-1)
                    txt(img,label,x+4,ly-3,.46,color)
            cv2.rectangle(img,(890,96),(1256,644),(33,27,21),-1)
            txt(img,"OPERATOR EVIDENCE",906,124,.65,cyan,2)
            txt(img,f"{len(tracks):02d}",908,190,1.9,ink,3)
            txt(img,"current detected people",908,214,.5,soft)
            txt(img,f"Source time  {ms/1000:05.2f} s",908,248,.52,ink)
            if frame is None:
                txt(img,"No matching observation",908,278,.5,amber)
            elif tracks:
                target=max(tracks,key=lambda t:t["risk_score"])
                tid=target["track_id"]
                txt(img,f"TRACK #{tid} / review",908,282,.7,ink,2)
                txt(img,f'Risk index  {target["risk_score"]}/100',908,311,.57,amber)
                txt(img,f'Detector confidence  {target["confidence"]*100:.0f}%',908,337,.52,cyan)
                txt(img,"Recent observations / 8 seconds",908,380,.5,soft)
                x0,x1,y0,y1=937,1237,406,548
                for value in (0,25,50,75,100):
                    yy=int(y1-value*(y1-y0)/100)
                    cv2.line(img,(x0,yy),(x1,yy),(73,62,50),1)
                    txt(img,value,906,yy+4,.36,soft)
                start=max(0,ms-8000); span=max(1000,ms-start)
                prev=None; prev_ms=None
                for j in range(bisect.bisect_left(times,start),i+1):
                    match=next((a for a in frames[j].get("swimmers",[]) if a["track_id"]==tid),None)
                    if match is None: prev=None; continue
                    px=int(x0+np.clip((times[j]-start)/span,0,1)*(x1-x0))
                    pts=[(px,int(y1-np.clip(v,0,100)*(y1-y0)/100)) for v in (match["risk_score"],match["confidence"]*100)]
                    for k,color in enumerate((amber,cyan)):
                        if prev is not None and times[j]-prev_ms<=750: cv2.line(img,prev[k],pts[k],color,2,cv2.LINE_AA)
                        cv2.circle(img,pts[k],2,color,-1)
                    prev,prev_ms=pts,times[j]
                txt(img,"Risk index",910,575,.46,amber)
                txt(img,"Detection confidence",1030,575,.46,cyan)
            else:
                txt(img,"No observed tracks",908,282,.56,soft)
                txt(img,"Absence of flags is not safety.",908,309,.45,soft)
            txt(img,"2D image-plane trails; no depth or pose inferred.",908,609,.42,soft)
            txt(img,"Experimental review only - not a rescue system.",24,674,.56,ink)
            txt(img,args.credit,24,699,.43,soft)
            out.write(img);count+=1
    finally:
        cap.release();out.release()
    print(json.dumps({"video_frames":count,"observation_draws":observed,"analysed_frames":len(frames)}))
    if observed==0:
        raise RuntimeError("No detections in source footage; do not present as successful detection demo")

if __name__=="__main__":
    main()
